"""Votes, ratings, and trips."""

from datetime import date

from pydantic import TypeAdapter

from skadi.social.rating_routes import Ratings
from skadi.social.trip_routes import TripView
from skadi.social.vote_routes import Votes
from tests.calendar_kit import make_facts
from tests.custom import cards
from tests.kit import Town
from tests.people import Json, Person
from tests.season import choose

VOTES = TypeAdapter(list[Votes])
TRIPS = TypeAdapter(list[TripView])


def _trips(person: Person, race: str) -> list[TripView]:
    """List the offers for a race."""
    return TRIPS.validate_json(person.call("GET", f"{race}/trips").content)


def test_votes_are_counted(town: Town) -> None:
    """A person has one vote, which can change or go away."""
    ana, rui = town.person("Ana"), town.person("Rui")
    team = town.team(ana, rui)
    choose(town, ana, team, terms={"stage": "candidate"})
    path = f"{team}/races/{cards(ana, team)[0].id}/vote"
    for person, value in ((ana, 2), (rui, 0), (rui, 1)):
        person.call("PUT", path, {"value": value}, 204)
    (found,) = VOTES.validate_json(rui.call("GET", f"{team}/votes").content)
    assert (found.yes, found.maybe, found.no, found.mine) == (1, 1, 0, 1)
    for _ in range(2):
        rui.call("PUT", path, {"value": None}, 204)
    (found,) = VOTES.validate_json(rui.call("GET", f"{team}/votes").content)
    assert (found.maybe, found.mine) == (0, None)


def test_ratings_stay_with_the_series(town: Town) -> None:
    """The opinion about one edition helps to decide about the next one."""
    ana, rui = town.person("Ana"), town.person("Rui")
    team = town.team(ana, rui)
    choose(town, ana, team, make_facts(start=date(2027, 2, 1)))
    first = f"{team}/races/{cards(ana, team)[0].id}/ratings"
    body: Json = {"overall": 5, "tips": "Leva frontal."}
    assert ana.refused("PUT", f"{first}/me", body, 409) == "not_over"
    assert ana.get(first, Ratings).average is None
    town.pass_time(days=25)
    ana.sign_in()
    rui.sign_in()
    ana.call("PUT", f"{first}/me", body, 204)
    rui.call("PUT", f"{first}/me", {"overall": 4}, 204)
    ana.call("PUT", f"{first}/me", {"overall": 3, "course": 2}, 204)
    town.world.calendar.put(make_facts(start=date(2028, 2, 1)), town.world.now)
    town.sync()
    (following,) = cards(ana, team)
    found = rui.get(f"{team}/races/{following.id}/ratings", Ratings)
    assert (found.average, [item.alias for item in found.items]) == (3.5, ["Ana", "Rui"])
    ana.call("DELETE", f"{first}/me", status=204)
    assert ana.refused("DELETE", f"{first}/me", status=404) == "not_found"


def test_a_car_fills_up(town: Town) -> None:
    """The driver has a place already."""
    ana, rui, eva = town.person("Ana"), town.person("Rui"), town.person("Eva")
    team = town.team(ana, rui, eva)
    race = choose(town, ana, team)
    offer: Json = {"kind": "car", "place": "Sete Rios", "places": 1}
    rui.call("POST", f"{race}/trips", offer, 204)
    path = f"{team}/trips/{_trips(eva, race)[0].id}"
    assert rui.refused("PUT", f"{path}/place", status=409) == "own_trip"
    for _ in range(2):
        eva.call("PUT", f"{path}/place", status=204)
    assert ana.refused("PUT", f"{path}/place", status=409) == "trip_full"
    assert [guest.alias for guest in _trips(ana, race)[0].guests] == ["Eva"]
    eva.call("DELETE", f"{path}/place", status=204)
    assert eva.refused("DELETE", f"{path}/place", status=404) == "not_found"
    assert eva.refused("DELETE", path) == "not_yours"
    ana.call("DELETE", path, status=204)
    assert ana.refused("DELETE", path, status=404) == "not_found"
