"""What a client must refuse to open."""

import pytest
from cryptography.exceptions import InvalidTag

from tests import reference as ref
from tests import vectors


@pytest.mark.parametrize(
    "name", ["team", "version", "race", "distance", "athlete", "envelope", "fields", "expires"]
)
def test_an_envelope_with_another_context_stays_closed(name: str) -> None:
    """Each bound value protects the envelope alone."""
    team, sealed = vectors.team_key(), vectors.sealed_envelope()
    with pytest.raises(InvalidTag):
        ref.unseal(team, sealed, vectors.envelope_context(**{name: "other"}))


def test_another_team_key_does_not_open_the_envelope() -> None:
    """A key that was rotated away is useless for new envelopes."""
    with pytest.raises(InvalidTag):
        ref.unseal(ref.private_key(99), vectors.sealed_envelope(), vectors.envelope_context())


def test_a_wrong_passphrase_does_not_unlock() -> None:
    """The tag of the wrapped key fails."""
    salt, nonce, bound = b"s" * 16, b"n" * 12, b"context"
    wrapped = ref.encrypt(ref.wrapping_key("right passphrase", salt), nonce, b"k" * 32, bound)
    with pytest.raises(InvalidTag):
        ref.decrypt(ref.wrapping_key("wrong passphrase", salt), nonce, wrapped, bound)
