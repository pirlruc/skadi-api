"""Past races and the series they belong to."""

import pytest
from pydantic import TypeAdapter

from skadi.history.lines import PastRaceView
from skadi.history.matching import Series, certain, suggest
from tests.calendar_kit import make_facts
from tests.kit import START, Town
from tests.people import Person

TABLE = TypeAdapter(list[PastRaceView])
KNOWN = [
    Series(series_key=key, name=key.title(), municipality="")
    for key in ("trail de sintra", "sao silvestre de lisboa", "sao silvestre do porto", "corrida")
]


def _table(person: Person, team: str) -> dict[str, PastRaceView]:
    """Return the past races by name."""
    rows = TABLE.validate_json(person.call("GET", f"{team}/history").content)
    return {f"{row.name} {row.year}": row for row in rows}


@pytest.mark.parametrize(
    ("name", "best", "sure"),
    [
        ("3.º Trail de Sintra 2023", "trail de sintra", True),
        ("Trail Sintra", "trail de sintra", True),
        ("S. Silvestre Lisboa", "sao silvestre de lisboa", False),
        ("Corrida", "corrida", True),
    ],
)
def test_names_find_their_series(name: str, best: str, sure: bool) -> None:
    """An exact name is certain. A similar one is a suggestion."""
    found = suggest(name, KNOWN)
    assert found[0].series_key == best
    assert certain(found) == (best if sure else None)


def test_two_good_answers_are_not_certain() -> None:
    """A person decides, and an unknown name has no suggestion."""
    twins = [
        Series(series_key=key, name=key, municipality="")
        for key in ("sao silvestre da amadora", "sao silvestre de amadora")
    ]
    assert certain(suggest("São Silvestre Amadora", twins)) is None
    assert suggest("Maratona de Berlim", KNOWN) == []


def test_import_and_answer_open_questions(town: Town) -> None:
    """A second import of the same file changes the numbers, not the answers."""
    ana, rui = town.person("Ana"), town.person("Rui")
    team = town.team(ana, rui)
    town.world.calendar.put(make_facts("Trail da Serra"), START)
    town.sync()
    rows = [
        {"year": 2022, "name": "Trail da Serra", "athletes": 7, "rating": 4.5},
        {"year": 2023, "name": "Serra Trail Noturno", "athletes": 3, "distances": "12 km"},
        {"year": 2023, "name": "Serra Trail Noturno", "athletes": 4},
    ]
    ana.post_json(f"{team}/history", {"rows": rows}, 204)
    table = _table(rui, team)
    assert table["Trail da Serra 2022"].series_key == "trail da serra"
    question = table["Serra Trail Noturno 2023"]
    assert (question.settled, question.athletes) == (False, 4)
    assert [item.series_key for item in question.suggestions] == ["trail da serra"]
    path = f"{team}/history/{question.id}"
    assert b"unknown_series" in ana.put_json(f"{path}/series", {"series_key": "outra"}, 422)
    ana.put_json(f"{path}/series", {"series_key": "trail da serra"}, 204)
    ana.post_json(f"{team}/history", {"rows": rows}, 204)
    assert _table(rui, team)["Serra Trail Noturno 2023"].series_key == "trail da serra"
    ana.put_json(f"{path}/series", {"series_key": None}, 204)
    assert _table(rui, team)["Serra Trail Noturno 2023"].settled


def test_the_table_can_be_edited(town: Town) -> None:
    """A new name is a new question. Other teams do not see the table."""
    ana, eva = town.person("Ana"), town.person("Eva")
    team, other = town.team(ana), town.team(eva)
    rows = [{"year": year, "name": "Corrida A", "athletes": 1} for year in (2022, 2024)]
    ana.post_json(f"{team}/history", {"rows": rows}, 204)
    path = f"{team}/history/{_table(ana, team)['Corrida A 2022'].id}"
    assert b"already_there" in ana.put_json(path, {**rows[0], "year": 2024}, 409)
    ana.put_json(f"{path}/series", {"series_key": None}, 204)
    renamed = {"year": 2022, "name": "Corrida B", "athletes": 2}
    assert b'"settled":false' in ana.put_json(path, renamed, 200)
    foreign = path.replace(team, other)
    assert eva.refused("DELETE", foreign, status=404) == "not_found"
    ana.call("DELETE", path, status=204)
    assert list(_table(ana, team)) == ["Corrida A 2024"]
