"""What leaves the service when something goes wrong, and what the logs keep."""

import logging
from pathlib import Path

import pytest
from sqlalchemy.exc import IntegrityError

from jsonkit import doc, line
from kit import Town
from people import Json
from skadi.auth import accounts

DETAIL = (
    'duplicate key value violates unique constraint "uq_users_email"\n'
    "Key (email)=(ana@example.org) already exists."
)


def _leaks(caplog: pytest.LogCaptureFixture) -> list[str]:
    """List the values of the row that reached the log."""
    text = " ".join(record.getMessage() + str(record.exc_info) for record in caplog.records)
    return [value for value in ("ana@example.org", "Key (email)") if value in text]


def _events(caplog: pytest.LogCaptureFixture) -> list[tuple[str, str]]:
    """List the event and the code of each line that the service wrote."""
    lines = [line(r.getMessage()) for r in caplog.records if r.name == "skadi"]
    return [(str(item["event"]), str(item["code"])) for item in lines]


def test_an_unexpected_error_is_a_problem_and_the_log_has_only_a_code(
    town: Town, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    """The value of a constraint never reaches the log or the reply."""

    def broken(*_: object) -> None:
        raise IntegrityError("INSERT INTO users", {"email": "ana@example.org"}, Exception(DETAIL))

    monkeypatch.setattr(accounts, "register", broken)
    body: Json = {"email": "ana@example.org", "alias": "Ana", "password": "uma palavra comprida"}
    with caplog.at_level(logging.DEBUG):
        reply = town.visitor().call("POST", "/auth/register", body, 500)
    assert doc(reply) == {"title": "Algo correu mal.", "status": 500, "code": "internal_error"}
    assert reply.headers["content-type"] == "application/problem+json"
    assert _leaks(caplog) == []
    assert _events(caplog) == [("unhandled_error", "IntegrityError")]


def test_the_image_writes_no_access_log() -> None:
    """The path of a calendar feed holds a token, and the line holds the address of the caller."""
    dockerfile = Path(__file__).parents[1].joinpath("Dockerfile").read_text(encoding="utf-8")
    command = next(line for line in dockerfile.splitlines() if line.startswith("CMD"))
    assert "--no-access-log" in command
