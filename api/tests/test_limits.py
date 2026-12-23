"""Limits on attempts, and where a request comes from."""

import json
from ipaddress import ip_network

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine

from kit import Town, World
from people import PHRASE, Json
from skadi.app import create_app
from skadi.auth.throttle import client_ip, proxy_policy
from skadi.config import Settings
from skadi.db import make_sessions
from skadi.deps import Context


def test_guessing_is_limited(town: Town) -> None:
    """Five attempts for one address from one place, then a pause."""
    ana = town.person("Ana")
    wrong: Json = {"email": ana.email, "password": "wrong"}
    for _ in range(5):
        assert ana.refused("POST", "/auth/login", wrong, 401) == "invalid_credentials"
    assert ana.refused("POST", "/auth/login", wrong, 429) == "too_many_attempts"
    town.pass_time(minutes=16)
    ana.sign_in()


def test_mails_are_limited(town: Town) -> None:
    """Nobody can fill a mailbox through this service."""
    visitor = town.visitor()
    body: Json = {"email": "ana@example.org"}
    for _ in range(5):
        visitor.call("POST", "/auth/password/forgot", body, 202)
    assert visitor.refused("POST", "/auth/password/forgot", body, 429) == "too_many_attempts"


PROXIES = [ip_network("10.0.0.0/8"), ip_network("fd00::/8")]


@pytest.mark.parametrize(
    ("peer", "header", "expected"),
    [
        # An unlisted peer can write any header, so only the peer counts.
        ("6.6.6.6", "1.2.3.4", "6.6.6.6"),
        # Through a listed proxy, the rightmost address that is not a proxy.
        ("10.0.0.1", "6.6.6.6, 1.2.3.4", "1.2.3.4"),
        ("10.0.0.1", "1.2.3.4, 10.0.0.7", "1.2.3.4"),
        ("10.0.0.1", "6.6.6.6, 1.2.3.4, 10.0.0.7, 10.0.0.8", "1.2.3.4"),
        # No header: the proxy itself.
        ("10.0.0.1", "", "10.0.0.1"),
        # Garbage after the last proxy: the last address that a proxy vouched for.
        ("10.0.0.1", "1.2.3.4, not-an-address, 10.0.0.7", "10.0.0.7"),
        ("10.0.0.1", "garbage", "10.0.0.1"),
        ("fd00::1", "2001:db8::1", "2001:db8::1"),
        # Only proxies in the chain: the leftmost of them.
        ("10.0.0.1", "10.0.0.2, 10.0.0.3", "10.0.0.2"),
    ],
)
def test_the_address_comes_only_from_listed_proxies(peer: str, header: str, expected: str) -> None:
    """A caller can write the first entries of the header, never the ones a proxy adds."""
    assert client_ip(peer, header, PROXIES, 10) == expected


def test_a_chain_is_followed_for_a_limited_number_of_hops() -> None:
    """Ten entries at most, and the last proxy that was read is the answer after that."""
    chain = ", ".join(["1.2.3.4", *[f"10.0.1.{number}" for number in range(10)]])
    assert client_ip("10.0.0.1", chain, PROXIES, 10) == "10.0.1.0"


def test_the_old_count_means_private_networks_and_that_many_hops() -> None:
    """TRUSTED_PROXIES=1 keeps working, and it is a deprecated setting."""
    networks, hops = proxy_policy(Settings(trusted_proxies=1))
    assert hops == 1
    assert client_ip("172.18.0.5", "6.6.6.6, 1.2.3.4", networks, hops) == "1.2.3.4"
    assert client_ip("172.18.0.5", "1.2.3.4, 10.9.9.9", networks, hops) == "10.9.9.9"
    assert client_ip("6.6.6.6", "1.2.3.4", networks, hops) == "6.6.6.6"
    assert proxy_policy(Settings()) == ([], 0)


def test_the_list_is_read_from_a_comma_separated_value() -> None:
    """One variable in Compose, and a list in the settings."""
    given = Settings(trusted_proxy_networks="172.30.0.5/32, fd00::/8")
    assert [str(network) for network in given.trusted_proxy_networks] == [
        "172.30.0.5/32",
        "fd00::/8",
    ]
    assert proxy_policy(given)[1] == 10


@pytest.fixture
def proxied(clean: Engine, settings: Settings) -> Town:
    """An application that trusts the proxies of 10.0.0.0/8."""
    own = settings.model_copy(update={"trusted_proxy_networks": PROXIES})
    world = World()
    app = Context(
        own, make_sessions(clean), world.send, world.calendar.fetch, world.push, world.clock
    )
    return Town(create_app(own, app), app, world)


def _login(client: TestClient, email: str, forged: str) -> int:
    """Try to sign in with a wrong password, and an address in the header."""
    reply = client.post(
        "/api/v1/auth/login",
        content=json.dumps({"email": email, "password": "wrong"}),
        headers={"x-forwarded-for": forged, "content-type": "application/json"},
    )
    return int(reply.status_code)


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
