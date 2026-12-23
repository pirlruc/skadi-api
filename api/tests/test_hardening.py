"""Limits that a stranger can reach: body size, mail login, push targets, and session age."""

from collections.abc import Iterator
from dataclasses import replace

import pytest
from fastapi.testclient import TestClient
from pydantic import SecretStr

from kit import Town
from people import Json, phone_tokens
from skadi.auth.schemas import Tokens
from skadi.config import Settings, validate_settings
from skadi.notices import push as pushing
from skadi.notices.models import PushAddress
from skadi.notices.notify import deliver_push

SECRET = SecretStr("s" * 32)
ADDRESS = "https://fcm.googleapis.com/fcm/send/abc"


def test_a_big_body_is_refused_before_it_is_read(town: Town) -> None:
    """The size is in the header, or it is counted while a stream arrives (APP-HTTP-001)."""
    client = TestClient(town.http_app, base_url="https://testserver")
    big = b"x" * (5 * 1024 * 1024)
    reply = client.post("/api/v1/auth/login", content=big, headers={"content-type": "text/plain"})
    assert (reply.status_code, reply.json()["code"]) == (413, "too_large")

    def stream() -> Iterator[bytes]:
        for _ in range(5):
            yield b"x" * (1024 * 1024)

    reply = client.post("/api/v1/auth/login", content=stream())
    assert (reply.status_code, reply.json()["code"]) == (413, "too_large")
    small: Json = {"email": "a@example.org", "password": "x"}
    assert client.post("/api/v1/auth/login", json=small).status_code == 401


def test_mail_credentials_are_not_sent_without_tls() -> None:
    """A login on a plain connection would send the password in the open (PY-SEC-009)."""
    plain = Settings(
        session_secret=SECRET,
        audit_secret=SECRET,
        public_url="https://testserver",
        smtp_user="skadi",
        smtp_tls=False,
    )
    with pytest.raises(SystemExit, match="SMTP_USER"):
        validate_settings(plain)
    validate_settings(plain.model_copy(update={"smtp_user": ""}))
    validate_settings(plain.model_copy(update={"smtp_tls": True}))


def test_a_push_goes_only_to_a_public_address() -> None:
    """The name is resolved first, and an address that is not public is refused (PY-SEC-008)."""
    seen: list[str] = []

    def resolve(_host: str) -> list[str]:
        return seen or ["127.0.0.1"]

    send = pushing.http_push(resolve=resolve)
    assert send(ADDRESS, "vapid t=x, k=y") == pushing.REFUSED
    for private in ("10.1.2.3", "169.254.169.254", "::1", "fd00::1"):
        seen[:] = [private]
        assert send(ADDRESS, "vapid t=x, k=y") == pushing.REFUSED
    seen[:] = ["8.8.8.8", "10.0.0.1"]
    assert send(ADDRESS, "vapid t=x, k=y") == pushing.REFUSED


def test_a_push_does_not_read_the_reply_body(address: str) -> None:
    """Only the status counts, so a large reply costs nothing."""
    send = pushing.http_push(resolve=lambda _host: ["127.0.0.1"], public_only=False)
    assert send(address + "huge", "vapid t=x, k=y") == 501


def test_one_bad_browser_does_not_stop_the_others(town: Town) -> None:
    """Each browser is tried on its own, and a gone one is deleted (PY-CONC-003)."""
    ana = town.person("Ana")
    with town.app.sessions() as db:
        for number in (1, 2, 3):
            db.add(PushAddress(user_id=ana.id, address=f"https://fcm.googleapis.com/{number}"))
        db.commit()
    calls: list[str] = []

    def push(address: str, _header: str) -> int:
        calls.append(address)
        if address.endswith("/1"):
            raise OSError("down")
        return 410 if address.endswith("/2") else 201

    app = replace(town.app, push=push)
    with app.sessions() as db:
        deliver_push(app, db, {"user": str(ana.id)})
        db.commit()
        left = [row.address for row in db.query(PushAddress)]
    assert sorted(calls) == [f"https://fcm.googleapis.com/{number}" for number in (1, 2, 3)]
    assert sorted(left) == ["https://fcm.googleapis.com/1", "https://fcm.googleapis.com/3"]


def test_a_phone_cannot_renew_a_session_for_ever(town: Town) -> None:
    """After 180 days the person signs in again."""
    ana = town.person("Ana")
    tokens = phone_tokens(ana)
    for _ in range(5):
        town.pass_time(days=35)
        body: Json = {"refresh_token": tokens.refresh_token}
        tokens = ana.send("POST", "/auth/refresh", body, Tokens)
    town.pass_time(days=10)
    body = {"refresh_token": tokens.refresh_token}
    assert ana.refused("POST", "/auth/refresh", body, 401) == "unauthenticated"
