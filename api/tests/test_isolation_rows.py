"""Rows that belong to another team or another account, and routes that only admins may call."""

from uuid import uuid4

from custom import custom
from jsonkit import rows
from kit import Town
from people import Person
from season import choose
from skadi.catalog.views import RaceView


def _first_id(person: Person, path: str) -> str:
    """Return the id of the first row that a list shows."""
    return str(rows(person.call("GET", path))[0]["id"])


def test_a_path_of_my_team_does_not_open_a_row_of_another(town: Town) -> None:
    """The team in the path is mine, the row is not: the row is not found."""
    ana, ze = town.person("Ana"), town.person("Ze")
    mine, other = town.team(ana), town.team(ze)
    race = ze.send("POST", f"{other}/races", custom(), RaceView, 201).id
    ze.call("POST", f"{other}/invitations", {"email": "x@example.org"}, 201)
    ze.post_json(
        f"{other}/history", {"rows": [{"year": 2022, "name": "Corrida", "athletes": 5}]}, 204
    )
    foreign = {
        "invitations": _first_id(ze, f"{other}/invitations"),
        "history": _first_id(ze, f"{other}/history"),
    }
    for method, path in [
        ("GET", f"{mine}/races/{race}"),
        ("PUT", f"{mine}/season/{race}"),
        ("DELETE", f"{mine}/invitations/{foreign['invitations']}"),
        ("DELETE", f"{mine}/history/{foreign['history']}"),
        ("PATCH", f"{mine}/enrollments/{uuid4()}"),
        ("DELETE", f"{mine}/trips/{uuid4()}"),
    ]:
        assert ana.refused(method, path, {}, 404) == "not_found"


def test_an_athlete_is_refused_on_every_admin_route(town: Town) -> None:
    """The admin routes of the team answer 403 to an athlete of the same team."""
    ana, rui = town.person("Ana"), town.person("Rui")
    team = town.team(ana, rui)
    race = choose(town, ana, team).split("/season/")[1]
    other = str(ana.id)
    for method, path in [
        ("PUT", team),
        ("POST", f"{team}/invitations"),
        ("GET", f"{team}/invitations"),
        ("PUT", f"{team}/members/{other}"),
        ("POST", f"{team}/races"),
        ("PUT", f"{team}/season/{race}"),
        ("DELETE", f"{team}/season/{race}"),
        ("GET", f"{team}/budget?year=2027"),
        ("PUT", f"{team}/scoring"),
        ("POST", f"{team}/history"),
        ("POST", f"{team}/key"),
        ("POST", f"{team}/envelopes/ask"),
    ]:
        assert rui.refused(method, path, {}, 403) == "admin_only", f"{method} {path}"
