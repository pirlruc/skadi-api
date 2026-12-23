"""What the published OpenAPI document promises (APP-HTTP-005, APP-HTTP-006)."""

from pathlib import Path

from jsonkit import at, tree

CLOSED = "Closed for v1"
DOCUMENT = tree(Path(__file__).parents[1].joinpath("openapi.json").read_bytes())


def test_closed_lists_say_that_they_are_final_for_v1() -> None:
    """A client may treat these four as complete until the next major version."""
    schemas = ("components", "schemas")
    wanted = [
        at(DOCUMENT, *schemas, "FieldName"),
        at(DOCUMENT, *schemas, "Scoring", "properties", "preset"),
        at(DOCUMENT, *schemas, "Scoring", "properties", "criteria"),
        at(DOCUMENT, *schemas, "Wrap", "properties", "method"),
    ]
    for schema in wanted:
        assert CLOSED in str(schema), schema
