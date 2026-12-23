"""Nobody reaches another team. The routes come from the published document."""

import json
import re
from collections.abc import Iterator
from uuid import uuid4

from pydantic import BaseModel

from custom import custom
from kit import Town
from people import Person
from season import choose
from skadi.catalog.views import RaceView

_PUBLIC = {
    *("/health", "/ready", "/invitations/preview", "/invitations/register"),
    "/calendar/{token}.ics",
    *("/auth/register", "/auth/verify", "/auth/login", "/auth/refresh"),
    *("/auth/password/forgot", "/auth/password/reset"),
}


class _Document(BaseModel):
    """The part of an OpenAPI document that lists the routes."""

    paths: dict[str, dict[str, object]]


def _routes(town: Town) -> Iterator[tuple[str, str]]:
    """Yield method and path of every route."""
    document = town.visitor().get("/openapi.json", _Document)
    for path, methods in document.paths.items():
        for method in methods:
            yield method.upper(), path.removeprefix("/api/v1")


def _filled(path: str) -> str:
    """Put an unknown id in every open parameter."""
    return re.sub(r"\{\w+\}", str(uuid4()), path)


def test_every_team_route_hides_other_teams(town: Town) -> None:
    """A signed-in stranger gets 404 before the body is even checked."""
    ana, stranger = town.person("Ana"), town.person("Rui")
    team = town.team(ana).removeprefix("/teams/")
    town.team(stranger)
    found = [route for route in _routes(town) if "{team_id}" in route[1]]
    assert len(found) >= 8
    for method, path in found:
        target = _filled(path.replace("{team_id}", team))
        assert stranger.refused(method, target, {}, 404) == "not_found"


def test_every_other_route_needs_a_session(town: Town) -> None:
    """The public routes are listed above on purpose."""
    visitor = town.visitor()
    closed = [route for route in _routes(town) if route[1] not in _PUBLIC]
    assert len(closed) >= 17
    for method, path in closed:
        assert visitor.refused(method, _filled(path), {}, 401) == "unauthenticated"


def _first_id(person: Person, path: str) -> str:
    """Return the id of the first row that a list shows."""
    rows = json.loads(person.call("GET", path).content)
    return str(rows[0]["id"])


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


def test_one_user_cannot_touch_the_rows_of_another(town: Town) -> None:
    """A session, an envelope, and a question belong to one account."""
    ana, rui = town.person("Ana"), town.person("Rui")
    session = _first_id(ana, "/auth/sessions")
    assert rui.refused("DELETE", f"/auth/sessions/{session}", None, 404) == "not_found"
    assert _first_id(ana, "/auth/sessions") == session
    assert rui.refused("DELETE", f"/me/envelopes/{uuid4()}", None, 404) == "not_found"
    assert rui.refused("DELETE", f"/me/questions/{uuid4()}", None, 404) == "not_found"
