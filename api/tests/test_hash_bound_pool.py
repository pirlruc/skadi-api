"""Hashing a password takes 64 MiB, so only a few hashes run at once (APP-AUTH-002)."""

from unittest.mock import patch

from argon2.exceptions import VerificationError

from jsonkit import code
from kit import Town
from people import PHRASE, Json
from skadi.auth import hash_pool, passwords


class _Refuses:
    """A hasher that refuses every password and remembers the hash it was given."""

    def __init__(self) -> None:
        """Start with no call."""
        self.hashes: list[str] = []

    def verify(self, digest: str, _password: str) -> bool:
        """Refuse."""
        self.hashes.append(digest)
        raise VerificationError


def test_a_full_pool_answers_busy_and_then_recovers(town: Town) -> None:
    """Known and unknown accounts get the same answer while every slot is taken."""
    ana = town.person("Ana")
    hash_pool.POOL.reset(1, 0.05)
    known: Json = {"email": ana.email, "password": PHRASE}
    unknown: Json = {"email": "nobody@example.org", "password": PHRASE}
    hash_pool.POOL.hold()
    for body in (known, unknown):
        reply = town.visitor().call("POST", "/auth/login", body, 503)
        assert code(reply) == "busy"
        assert reply.headers["retry-after"] == "5"
    hash_pool.POOL.release()
    town.visitor().call("POST", "/auth/login", known, 200)
    assert town.visitor().refused("POST", "/auth/login", unknown, 401) == "invalid_credentials"
    hash_pool.POOL.reset(2, 2.0)


def test_an_unknown_account_still_costs_a_hash() -> None:
    """The same work for a stranger, so the time does not tell who has an account."""
    hasher = _Refuses()
    with patch.object(passwords, "_HASHER", hasher):
        assert passwords.password_matches(None, "anything") is False
    assert hasher.hashes == [passwords.NOBODY]
