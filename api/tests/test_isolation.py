"""Nobody reaches another team. The routes come from the published document."""

import re
from collections.abc import Iterator
from uuid import uuid4

from pydantic import BaseModel

from tests.kit import Town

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
