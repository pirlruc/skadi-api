"""Names on result lists, and what a result protects."""

from datetime import date

from pydantic import TypeAdapter

from skadi.catalog.views import RaceView
from skadi.results.name_routes import Names, Wanted
from tests.custom import cards, custom
from tests.kit import Town
from tests.people import Json
from tests.season import race_of_two

WANTED = TypeAdapter(list[Wanted])
RUN: Json = {"distance_km": 12.0, "seconds": 4200}


def test_admins_know_who_to_look_for(town: Town) -> None:
    """Athletes choose which names they show."""
    ana, rui, _, path = race_of_two(town)
    rui.call("PUT", "/me/result-names", {"names": ["Rui S. Costa", "R. Costa"]}, 204)
    assert rui.get("/me/result-names", Names).names == ["R. Costa", "Rui S. Costa"]
    url = path.replace("/races/", "/season/") + "/wanted"
    (found,) = WANTED.validate_json(ana.call("GET", url).content)
    assert (found.alias, found.names) == ("Rui", ["R. Costa", "Rui S. Costa"])
    assert rui.refused("GET", url) == "admin_only"


def test_a_race_with_results_stays(town: Town) -> None:
    """Its name is part of the statistics."""
    ana = town.person("Ana")
    team = town.team(ana)
    body = custom(start_date=date(2027, 1, 9).isoformat())
    added = ana.send("POST", f"{team}/races", body, RaceView, 201)
    assert len(cards(ana, team, "?first=2027-01-01")) == 1
    path = f"{team}/races/{added.id}"
    ana.call("PUT", f"{path}/results/me", RUN)
    assert ana.refused("DELETE", path, status=409) == "race_in_use"
