"""Hashing a password takes 64 MiB, so only a few hashes run at once (APP-AUTH-002)."""

from unittest.mock import patch

import pytest
from argon2.exceptions import VerificationError

from kit import Town
from people import PHRASE, Json
from skadi.auth import passwords
from skadi.config import Settings

MIB = 1024 * 1024


@pytest.mark.parametrize(
    ("memory", "cpus", "expected"),
    [
        (512 * MIB, 8, 2),
        (512 * MIB, 1, 1),
        (64 * MIB, 8, 1),
        (16 * 1024 * MIB, 4, 4),
        (64 * 1024 * MIB, 64, 16),
        (None, 3, 3),
    ],
)
def test_the_default_slots_follow_the_memory_and_the_cpus(
    memory: int | None, cpus: int, expected: int
) -> None:
    """A quarter of the memory, 64 MiB each, at least one and at most the processors."""
    assert passwords.default_slots(memory, cpus) == expected


def test_the_settings_choose_the_slots() -> None:
    """The count and the wait come from the environment, within bounds."""
    chosen = Settings(password_hash_slots=3, password_hash_wait_seconds=0.5)
    assert (chosen.password_hash_slots, chosen.password_hash_wait_seconds) == (3, 0.5)
    with pytest.raises(ValueError, match="password_hash_slots"):
        Settings(password_hash_slots=0)
    with pytest.raises(ValueError, match="password_hash_slots"):
        Settings(password_hash_slots=17)
    with pytest.raises(ValueError, match="password_hash_wait_seconds"):
        Settings(password_hash_wait_seconds=0)


def test_a_full_pool_answers_busy_and_then_recovers(town: Town) -> None:
    """Known and unknown accounts get the same answer while every slot is taken."""
    ana = town.person("Ana")
    passwords.POOL.reset(1, 0.05)
    known: Json = {"email": ana.email, "password": PHRASE}
    unknown: Json = {"email": "nobody@example.org", "password": PHRASE}
    passwords.POOL.hold()
    for body in (known, unknown):
        reply = town.visitor().call("POST", "/auth/login", body, 503)
        assert reply.json()["code"] == "busy"
        assert reply.headers["retry-after"] == "5"
    passwords.POOL.release()
    town.visitor().call("POST", "/auth/login", known, 200)
    assert town.visitor().refused("POST", "/auth/login", unknown, 401) == "invalid_credentials"
    passwords.POOL.reset(2, 2.0)


class _Refuses:
    """A hasher that refuses every password and remembers the hash it was given."""

    def __init__(self) -> None:
        """Start with no call."""
        self.hashes: list[str] = []

    def verify(self, digest: str, _password: str) -> bool:
        """Refuse."""
        self.hashes.append(digest)
        raise VerificationError


def test_an_unknown_account_still_costs_a_hash() -> None:
    """The same work for a stranger, so the time does not tell who has an account."""
    hasher = _Refuses()
    with patch.object(passwords, "_HASHER", hasher):
        assert passwords.password_matches(None, "anything") is False
    assert hasher.hashes == [passwords.NOBODY]
