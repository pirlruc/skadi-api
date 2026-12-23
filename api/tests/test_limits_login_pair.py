"""Limits on attempts, and where a request comes from."""

import json
from ipaddress import ip_network

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine

from kit import Town, World
from people import PHRASE, Json
from skadi.app import create_app
from skadi.config import Settings
from skadi.db import make_sessions
from skadi.deps import Context


def _login(client: TestClient, email: str, forged: str) -> int:
    """Try to sign in with a wrong password, and an address in the header."""
    reply = client.post(
        "/api/v1/auth/login",
        content=json.dumps({"email": email, "password": "wrong"}),
        headers={"x-forwarded-for": forged, "content-type": "application/json"},
    )
    return int(reply.status_code)


@pytest.fixture
def proxied(clean: Engine, settings: Settings) -> Town:
    """An application that trusts the proxies of 10.0.0.0/8."""
    own = settings.model_copy(update={"trusted_proxy_networks": PROXIES})
    world = World()
    app = Context(
        own, make_sessions(clean), world.send, world.calendar.fetch, world.push, world.clock
    )
    return Town(create_app(own, app), app, world)


PROXIES = [ip_network("10.0.0.0/8"), ip_network("fd00::/8")]


def test_a_forged_header_from_an_unlisted_client_counts_against_the_client(
    proxied: Town,
) -> None:
    """Thirty one tries with thirty one made-up addresses are still one caller."""
    client = TestClient(proxied.http_app, base_url="https://testserver")
    codes = [_login(client, f"x{number}@example.org", f"6.6.{number}.1") for number in range(31)]
    assert codes[:30] == [401] * 30
    assert codes[30] == 429


def test_strangers_cannot_lock_an_account_out(proxied: Town) -> None:
    """Many addresses guess one account. The owner, from another address, still gets in."""
    ana = proxied.person("Ana")
    through = TestClient(proxied.http_app, base_url="https://testserver", client=("10.0.0.1", 1))
    for number in range(11):
        for _ in range(5):
            assert _login(through, ana.email, f"6.6.6.{number}") == 401
    own: Json = {"email": ana.email, "password": PHRASE}
    reply = through.post("/api/v1/auth/login", json=own, headers={"x-forwarded-for": "7.7.7.7"})
    assert reply.status_code == 200
