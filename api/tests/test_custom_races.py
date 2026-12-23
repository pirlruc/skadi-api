"""Races that a team adds itself."""

from uuid import uuid4

from skadi.catalog.views import RaceView
from tests.calendar_kit import make_facts
from tests.custom import cards, custom
from tests.kit import START, Town
from tests.people import Json


def test_a_team_adds_its_own_race(town: Town) -> None:
    """Other teams never see it, and athletes cannot change it."""
    ana, rui, eva = town.person("Ana"), town.person("Rui"), town.person("Eva")
    team, other = town.team(ana, rui), town.team(eva)
    assert rui.refused("POST", f"{team}/races", custom()) == "admin_only"
    race = ana.send("POST", f"{team}/races", custom(), RaceView, 201)
    assert race.facts.series_key == "10 km da aldeia"
    assert race.facts.distances[0].distance_bucket == "10k"
    assert [card.custom for card in cards(rui, team)] == [True]
    assert cards(eva, other) == []
    assert eva.refused("GET", f"{other}/races/{race.id}", status=404) == "not_found"
    path = f"{team}/races/{race.id}"
    ana.call("DELETE", path, status=204)
    assert cards(ana, team) == []


def test_a_changed_race_keeps_its_distances(town: Town) -> None:
    """A distance that is sent with its id stays, and a missing one is withdrawn."""
    ana = town.person("Ana")
    team = town.team(ana)
    race = ana.send("POST", f"{team}/races", custom(), RaceView, 201)
    first = race.facts.distances[0].id
    kept: dict[str, str] = {"id": str(first), "name": "Corrida", "distance_km": "10"}
    foreign: dict[str, str] = {"id": str(uuid4()), "name": "Caminhada", "distance_km": "5"}
    path = f"{team}/races/{race.id}"
    body: Json = {**custom(), "distances": [kept, foreign]}
    race = ana.send("PUT", path, body, RaceView)
    assert race.facts.distances[0].id == first
    assert str(race.facts.distances[1].id) != foreign["id"]
    race = ana.send("PUT", path, {**body, "distances": [foreign]}, RaceView)
    assert [item.is_active for item in race.facts.distances] == [True, False, False]


def test_races_of_the_calendar_cannot_be_changed(town: Town) -> None:
    """The next read would undo the change."""
    ana = town.person("Ana")
    team = town.team(ana)
    town.world.calendar.put(make_facts(), START)
    town.sync()
    path = f"{team}/races/{cards(ana, team)[0].id}"
    assert ana.refused("PUT", path, custom(), 404) == "not_found"
    assert ana.refused("DELETE", path, status=404) == "not_found"


def test_refuses_an_address_that_runs_code(town: Town) -> None:
    """Links must be web addresses."""
    ana = town.person("Ana")
    team = town.team(ana)
    body = custom(official_url="javascript:alert(1)")
    assert ana.refused("POST", f"{team}/races", body, 422) == "invalid_request"
