"""Limits that a stranger can reach: body size, mail login, push targets, and session age."""

from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient
from pydantic import SecretStr

from jsonkit import code
from kit import Town
from people import Json
from skadi.config import Settings, validate_settings

SECRET = SecretStr("s" * 32)


def test_a_big_body_is_refused_before_it_is_read(town: Town) -> None:
    """The size is in the header, or it is counted while a stream arrives (APP-HTTP-001)."""
    client = TestClient(town.http_app, base_url="https://testserver")
    big = b"x" * (5 * 1024 * 1024)
    reply = client.post("/api/v1/auth/login", content=big, headers={"content-type": "text/plain"})
    assert (reply.status_code, code(reply)) == (413, "too_large")

    def stream() -> Iterator[bytes]:
        for _ in range(5):
            yield b"x" * (1024 * 1024)

    reply = client.post("/api/v1/auth/login", content=stream())
    assert (reply.status_code, code(reply)) == (413, "too_large")
    small: Json = {"email": "a@example.org", "password": "x"}
    assert client.post("/api/v1/auth/login", json=small).status_code == 401


def _settings(user: str, tls: bool) -> Settings:
    """Build settings with a mail user and a TLS choice."""
    return Settings(
        session_secret=SECRET,
        audit_secret=SECRET,
        public_url="https://testserver",
        smtp_user=user,
        smtp_tls=tls,
    )


def test_mail_credentials_are_not_sent_without_tls() -> None:
    """A login on a plain connection would send the password in the open (PY-SEC-009)."""
    plain = _settings(user="skadi", tls=False)
    with pytest.raises(SystemExit, match="SMTP_USER"):
        validate_settings(plain)
    validate_settings(_settings(user="", tls=False))
    validate_settings(_settings(user="skadi", tls=True))
