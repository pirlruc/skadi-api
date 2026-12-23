"""What the published OpenAPI document promises (APP-HTTP-005, APP-HTTP-006)."""

import json
from pathlib import Path

DOCUMENT = json.loads(Path(__file__).parents[1].joinpath("openapi.json").read_text("utf-8"))
CLOSED = "Closed for v1"


def _successes() -> list[tuple[str, str, str, dict[str, object]]]:
    """List every response with a body of a success status."""
    found = []
    for path, operations in DOCUMENT["paths"].items():
        for method, operation in operations.items():
            for status, reply in operation["responses"].items():
                for media, body in reply.get("content", {}).items():
                    if status.startswith("2"):
                        found.append((f"{method} {path}", status, media, body.get("schema", {})))
    return found


def test_no_success_has_an_untyped_body() -> None:
    """A reply with no content declares none, and every other one has a type."""
    untyped = [(op, status) for op, status, _, schema in _successes() if not schema]
    assert untyped == []


def test_the_calendar_feed_declares_its_media_type() -> None:
    """A calendar app gets text/calendar, and the document says so."""
    reply = DOCUMENT["paths"]["/api/v1/calendar/{token}.ics"]["get"]["responses"]["200"]
    assert list(reply["content"]) == ["text/calendar"]


def test_closed_lists_say_that_they_are_final_for_v1() -> None:
    """A client may treat these four as complete until the next major version."""
    schemas = DOCUMENT["components"]["schemas"]
    wanted = [
        schemas["FieldName"],
        schemas["Scoring"]["properties"]["preset"],
        schemas["Scoring"]["properties"]["criteria"],
        schemas["Wrap"]["properties"]["method"],
    ]
    for schema in wanted:
        assert CLOSED in json.dumps(schema), schema
