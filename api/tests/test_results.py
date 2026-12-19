"""Results that people enter or that an admin matches."""

from pydantic import TypeAdapter

from skadi.notices.routes import NoticePage
from skadi.results.entry import ResultView
from tests.kit import Town
from tests.people import Json, Person
from tests.season import race_of_two

RESULTS = TypeAdapter(list[ResultView])
RUN: Json = {"distance_km": 12.0, "seconds": 4200, "overall_rank": 31, "finishers": 400}


def _results(person: Person, race: str) -> list[ResultView]:
    """Return the results that a person sees."""
    return RESULTS.validate_json(person.call("GET", f"{race}/results").content)


def test_an_athlete_enters_a_result(town: Town) -> None:
    """After the race. A second entry replaces the first one."""
    ana, rui, _, path = race_of_two(town)
    assert rui.refused("PUT", f"{path}/results/me", RUN, 409) == "not_over"
    town.pass_time(days=4)
    assert rui.refused("PUT", f"{path}/results/me", {"distance_km": 12}, 422) == "invalid_time"
    for seconds in (4300, 4200):
        rui.call("PUT", f"{path}/results/me", {**RUN, "seconds": seconds})
    (found,) = _results(ana, path)
    assert (found.alias, found.seconds, found.confirmed) == ("Rui", 4200, True)
    assert ana.refused("DELETE", path, status=404) == "not_found"


def test_an_unsure_match_waits_for_the_athlete(town: Town) -> None:
    """Teammates do not see it before that."""
    ana, rui, team, path = race_of_two(town)
    eva = town.person("Eva")
    ana.call("POST", f"{team}/invitations", {"email": eva.email}, 201)
    eva.call("POST", "/invitations/accept", {"token": town.link(eva.email)})
    town.pass_time(days=4)
    rows = [{**RUN, "user_id": str(rui.id), "confirmed": False}]
    ana.post_json(f"{path}/results", {"rows": rows}, 204)
    assert _results(eva, path) == []
    assert len(_results(ana, path)) == 1
    assert rui.get("/me/notices", NoticePage).items[0].kind == "result_match"
    match = f"{team}/results/{_results(rui, path)[0].id}"
    assert eva.refused("POST", f"{match}/confirm", status=404) == "not_found"
    rui.call("POST", f"{match}/confirm", status=204)
    assert len(_results(eva, path)) == 1
    rui.call("DELETE", match, status=204)
    assert _results(ana, path) == []
    stranger = [{**RUN, "user_id": str(town.person("Zé").id), "confirmed": True}]
    assert b"not_a_member" in ana.post_json(f"{path}/results", {"rows": stranger}, 422)
