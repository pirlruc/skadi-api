"""What the published OpenAPI document promises (APP-HTTP-005, APP-HTTP-006)."""

from pathlib import Path

from jsonkit import Tree, at, obj, tree

DOCUMENT = tree(Path(__file__).parents[1].joinpath("openapi.json").read_bytes())


def _successes() -> list[tuple[str, str, Tree]]:
    """List every response with a body of a success status: operation, status, and schema."""
    replies = [
        (f"{method} {path}", status, obj(reply))
        for path, operations in obj(at(DOCUMENT, "paths")).items()
        for method, operation in obj(operations).items()
        for status, reply in obj(at(operation, "responses")).items()
        if status.startswith("2")
    ]
    return [
        (name, status, obj(body).get("schema", {}))
        for name, status, reply in replies
        for body in obj(reply.get("content", {})).values()
    ]


def test_no_success_has_an_untyped_body() -> None:
    """A reply with no content declares none, and every other one has a type."""
    assert [(name, status) for name, status, schema in _successes() if not schema] == []


def test_the_calendar_feed_declares_its_media_type() -> None:
    """A calendar app gets text/calendar, and the document says so."""
    reply = at(DOCUMENT, "paths", "/api/v1/calendar/{token}.ics", "get", "responses", "200")
    assert list(obj(obj(reply)["content"])) == ["text/calendar"]
