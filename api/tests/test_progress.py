"""The order of the states of an enrollment."""

from skadi.season.views import EnrollmentView, SeasonRace
from tests.kit import Town
from tests.people import Json
from tests.season import choose, join


def test_enrollments_move_in_order(town: Town) -> None:
    """The athlete cannot change an enrollment that the organizer has."""
    ana, rui = town.person("Ana"), town.person("Rui")
    team = town.team(ana, rui)
    race = choose(town, ana, team)
    own = join(rui, race)
    path = f"{team}/enrollments/{own.id}"
    assert rui.refused("PATCH", path, {"status": "approved"}) == "admin_only"
    assert ana.refused("PATCH", path, {"status": "confirmed"}, 409) == "wrong_order"
    many: Json = {"enrollment_ids": [str(own.id)], "status": "approved"}
    ana.call("POST", f"{team}/enrollments/progress", many, 204)
    assert join(rui, race).status == "approved"
    assert join(rui, race, distance=1).status == "interested"
    for status in ("approved", "enrolled", "enrolled"):
        ana.send("PATCH", path, {"status": status}, EnrollmentView)
    assert rui.refused("DELETE", f"{race}/me", status=409) == "already_enrolled"
    ana.send("PATCH", path, {"status": "cancelled"}, EnrollmentView)
    assert rui.get(race, SeasonRace).runners == []


def test_other_teams_cannot_reach_an_enrollment(town: Town) -> None:
    """Also not with the path of their own team."""
    ana, eva = town.person("Ana"), town.person("Eva")
    team, other = town.team(ana), town.team(eva)
    own = join(ana, choose(town, ana, team))
    path = f"{other}/enrollments/{own.id}"
    assert eva.refused("PATCH", path, {"status": "approved"}, 404) == "not_found"
