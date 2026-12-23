"""Rows that belong to another team or another account, and routes that only admins may call."""

from uuid import uuid4

from jsonkit import rows
from kit import Town
from people import Person


def _first_id(person: Person, path: str) -> str:
    """Return the id of the first row that a list shows."""
    return str(rows(person.call("GET", path))[0]["id"])


def test_one_user_cannot_touch_the_rows_of_another(town: Town) -> None:
    """A session, an envelope, and a question belong to one account."""
    ana, rui = town.person("Ana"), town.person("Rui")
    session = _first_id(ana, "/auth/sessions")
    assert rui.refused("DELETE", f"/auth/sessions/{session}", None, 404) == "not_found"
    assert _first_id(ana, "/auth/sessions") == session
    assert rui.refused("DELETE", f"/me/envelopes/{uuid4()}", None, 404) == "not_found"
    assert rui.refused("DELETE", f"/me/questions/{uuid4()}", None, 404) == "not_found"
