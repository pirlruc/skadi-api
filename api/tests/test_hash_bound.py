"""Hashing a password takes 64 MiB, so only a few hashes run at once (APP-AUTH-002)."""

import pytest

from skadi.auth import hash_pool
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
    assert hash_pool.default_slots(memory, cpus) == expected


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
