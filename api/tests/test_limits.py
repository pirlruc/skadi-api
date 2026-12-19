"""Limits on attempts, and where a request comes from."""

from fastapi import Request

from skadi.auth.throttle import client_ip
from tests.kit import Town
from tests.people import Json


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


def _request(forwarded: str) -> Request:
    """Return a request that came through proxies."""
    headers = [(b"x-forwarded-for", forwarded.encode())]
    return Request({"type": "http", "headers": headers, "client": ("10.0.0.1", 1)})


def test_the_address_comes_only_from_trusted_proxies() -> None:
    """A caller can write the first entries of the header, never the last ones."""
    assert client_ip(_request("6.6.6.6, 1.2.3.4"), 0) == "10.0.0.1"
    assert client_ip(_request("6.6.6.6, 1.2.3.4"), 1) == "1.2.3.4"
    assert client_ip(_request("1.2.3.4"), 2) == "10.0.0.1"
    assert client_ip(_request(""), 1) == "10.0.0.1"
