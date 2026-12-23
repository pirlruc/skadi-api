"""The vectors of protocol 1.1, and the reference code that makes them."""

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import ec

import reference as ref
import vectors
from vectors_1_1 import committed


def test_the_fingerprint_of_a_user_key_binds_the_user() -> None:
    """The same key under another user id has another fingerprint."""
    file = committed()
    key = file.user_key
    public = ref.unb64(key.public_key)
    assert ref.user_fingerprint(key.user_id, public) == key.fingerprint
    assert ref.user_fingerprint(vectors.ATHLETE, public) != key.fingerprint
    assert len(key.fingerprint.split()) == 4
    assert ref.fingerprint(vectors.TEAM, public) != key.fingerprint


def test_a_team_key_is_accepted_only_for_its_own_public_key() -> None:
    """The four cases of 7.2, run from the file."""
    file = committed()
    assert [row.accepted for row in file.key_match] == [True, False, False, False]
    for row in file.key_match:
        private = serialization.load_der_private_key(ref.unb64(row.private_key), None)
        assert isinstance(private, ec.EllipticCurvePrivateKey)
        assert ref.holds(private, ref.unb64(row.listed)) is row.accepted
