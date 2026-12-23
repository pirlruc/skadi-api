"""Limits on attempts, and where a request comes from."""

from kit import Town
from people import Json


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
