"""Lists of races and scores come in pages (APP-PAGE-002)."""

from datetime import date

import pytest

from calendar_kit import make_facts
from kit import START, Town
from people import Person
from skadi.scoring.routes import Ranking


def _team(town: Town) -> tuple[Person, str]:
    """Return an admin and a team over a calendar of three races."""
    ana = town.person("Ana")
    team = town.team(ana)
    for number in range(3):
        facts = make_facts(f"Prova {number}", date(2027, 4, 11 + number))
        town.world.calendar.put(facts, START)
    town.sync()
    return ana, team


def test_races_come_in_pages(town: Town) -> None:
    """A page of two, the cursor in a header, and the rest on the next page."""
    ana, team = _team(town)
    first = ana.call("GET", f"{team}/races?limit=2")
    names = [item["facts"]["name"] if "facts" in item else item["name"] for item in first.json()]
    assert names == ["Prova 0", "Prova 1"]
    cursor = first.headers["x-next-cursor"]
    second = ana.call("GET", f"{team}/races?limit=2&cursor={cursor}")
    assert [item["name"] for item in second.json()] == ["Prova 2"]
    assert "x-next-cursor" not in second.headers
    everything = ana.call("GET", f"{team}/races")
    assert len(everything.json()) == 3
    assert "x-next-cursor" not in everything.headers


@pytest.mark.parametrize("query", ["limit=0", "limit=501", "cursor=nonsense", "cursor=-4"])
def test_a_bad_page_is_refused(town: Town, query: str) -> None:
    """The limit has bounds, and a cursor is one that the service gave."""
    ana, team = _team(town)
    assert ana.refused("GET", f"{team}/races?{query}", status=422) in {
        "invalid_request",
        "invalid_cursor",
    }
    assert ana.refused("GET", f"{team}/ranking?{query}", status=422) in {
        "invalid_request",
        "invalid_cursor",
    }


def test_the_ranking_comes_in_pages(town: Town) -> None:
    """The score is of the whole calendar, and the page is a part of the order."""
    ana, team = _team(town)
    whole = ana.get(f"{team}/ranking", Ranking)
    first = ana.get(f"{team}/ranking?limit=2", Ranking)
    assert whole.next_cursor is None
    assert first.next_cursor is not None
    last = ana.get(f"{team}/ranking?limit=2&cursor={first.next_cursor}", Ranking)
    assert [item.race_id for item in [*first.items, *last.items]] == [
        item.race_id for item in whole.items
    ]
    assert last.next_cursor is None
