"""Athletes sign up for races of the season."""

from datetime import timedelta

from skadi.catalog.views import RaceView
from skadi.season.views import SeasonRace
from tests.custom import custom
from tests.kit import START, Town
from tests.season import choose


def test_signing_up_has_limits(town: Town) -> None:
    """The race must be chosen, open, and offer the distance."""
    ana, rui = town.person("Ana"), town.person("Rui")
    team = town.team(ana, rui)
    race = choose(town, ana, team, terms={"stage": "candidate"})
    assert rui.refused("PUT", f"{race}/me", {}, 409) == "not_selected"
    deadline = (START + timedelta(days=9)).isoformat()
    ana.send("PUT", race, {"deadline": deadline}, SeasonRace)
    assert rui.refused("PUT", f"{race}/me", {}, 422) == "unknown_distance"
    assert rui.refused("DELETE", f"{race}/me", status=404) == "not_found"
    town.pass_time(days=10)
    rui.sign_in()
    assert rui.refused("PUT", f"{race}/me", {}, 409) == "deadline_passed"


def test_a_race_without_distances_or_cancelled(town: Town) -> None:
    """Athletes can sign up before the distances are known."""
    ana = town.person("Ana")
    team = town.team(ana)
    added = ana.send("POST", f"{team}/races", custom(), RaceView, 201)
    race = f"{team}/season/{added.id}"
    ana.send("PUT", race, {}, SeasonRace)
    ana.send("PUT", f"{team}/races/{added.id}", custom(status="cancelled"), RaceView)
    assert ana.refused("PUT", f"{race}/me", {}, 409) == "race_over"
