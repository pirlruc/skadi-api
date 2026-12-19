"""The races that a team chooses."""

from uuid import uuid4

from skadi.catalog.views import RaceView
from skadi.season.views import SeasonRace
from tests.custom import custom
from tests.kit import Town
from tests.people import Json
from tests.season import calendar, choose, join


def test_a_chosen_race_is_in_the_calendar(town: Town) -> None:
    """Every member sees the terms, and who goes by alias."""
    ana, rui = town.person("Ana"), town.person("Rui")
    team = town.team(ana, rui)
    race = choose(town, ana, team, terms={"subsidy_kind": "cap", "subsidy_value": 1000})
    assert calendar(rui, team)[0].mine is None
    join(rui, race)
    (entry,) = calendar(rui, team)
    assert (entry.terms.stage, entry.going) == ("selected", 1)
    assert entry.mine is not None
    assert [row.alias for row in ana.get(race, SeasonRace).runners] == ["Rui"]
    assert calendar(ana, team, 2026) == []


def test_only_admins_choose(town: Town) -> None:
    """A race outside the season does not exist there."""
    ana, rui = town.person("Ana"), town.person("Rui")
    team = town.team(ana, rui)
    race = choose(town, ana, team)
    assert rui.refused("PUT", race, {}) == "admin_only"
    assert ana.refused("GET", f"{team}/season/{uuid4()}", status=404) == "not_found"
    assert ana.refused("PUT", f"{team}/season/{uuid4()}", {}, 404) == "not_found"


def test_terms_must_fit_the_race(town: Town) -> None:
    """Unknown distances, odd percentages, and late deadlines are refused."""
    ana = town.person("Ana")
    team = town.team(ana)
    race = choose(town, ana, team)
    wrong: Json = {"distance_ids": [str(uuid4())]}
    assert ana.refused("PUT", race, wrong, 422) == "unknown_distance"
    wrong = {"subsidy_kind": "percent", "subsidy_value": 101}
    assert ana.refused("PUT", race, wrong, 422) == "invalid_percent"
    wrong = {"deadline": "2027-04-13T00:00:00Z"}
    assert ana.refused("PUT", race, wrong, 422) == "late_deadline"


def test_a_race_leaves_the_season_when_nobody_goes(town: Town) -> None:
    """A custom race can be deleted only after that."""
    ana = town.person("Ana")
    team = town.team(ana)
    added = ana.send("POST", f"{team}/races", custom(), RaceView, 201)
    race = f"{team}/season/{added.id}"
    ana.send("PUT", race, {}, SeasonRace)
    join(ana, race)
    assert ana.refused("DELETE", f"{team}/races/{added.id}", status=409) == "race_in_use"
    assert ana.refused("DELETE", race, status=409) == "has_runners"
    ana.call("DELETE", f"{race}/me", status=204)
    ana.call("DELETE", race, status=204)
    ana.call("DELETE", f"{team}/races/{added.id}", status=204)
