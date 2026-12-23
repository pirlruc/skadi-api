"""The vectors of protocol 1.1, and the reference code that makes them."""

import json
from typing import Any

import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import ec

import reference as ref
import vectors
import vectors_1_1


@pytest.fixture(scope="module", name="file")
def _file() -> dict[str, Any]:
    """Read the committed vectors."""
    loaded: dict[str, Any] = json.loads(vectors_1_1.TARGET.read_text(encoding="utf-8"))
    return loaded


def test_the_committed_vectors_are_reproduced() -> None:
    """Every value equals the file. Only a signature is random."""
    built = json.dumps(vectors_1_1.build(), indent=2, ensure_ascii=False).splitlines()
    stored = vectors_1_1.TARGET.read_text(encoding="utf-8").splitlines()
    changed = [line.split(":")[0].strip() for line in set(built) ^ set(stored)]
    assert set(changed) <= {'"signature"'}


def test_version_1_is_untouched() -> None:
    """The first file still has the keys of version 1, and none of 1.1."""
    first = json.loads(vectors.TARGET.read_text(encoding="utf-8"))
    assert set(first) == {"ids", "vault", "team_key", "envelope", "profile", "audit"}


def test_the_fingerprint_of_a_user_key_binds_the_user(file: dict[str, Any]) -> None:
    """The same key under another user id has another fingerprint."""
    key = file["user_key"]
    public = ref.unb64(key["public_key"])
    assert ref.user_fingerprint(key["user_id"], public) == key["fingerprint"]
    assert ref.user_fingerprint(vectors.ATHLETE, public) != key["fingerprint"]
    assert len(key["fingerprint"].split()) == 4
    assert ref.fingerprint(vectors.TEAM, public) != key["fingerprint"]


def test_a_team_key_is_accepted_only_for_its_own_public_key(file: dict[str, Any]) -> None:
    """The four cases of 7.2, run from the file."""
    assert [row["accepted"] for row in file["key_match"]] == [True, False, False, False]
    for row in file["key_match"]:
        private = serialization.load_der_private_key(ref.unb64(row["private_key"]), None)
        assert isinstance(private, ec.EllipticCurvePrivateKey)
        assert ref.holds(private, ref.unb64(row["listed"])) is row["accepted"]


def test_an_envelope_is_checked_before_it_is_decrypted(file: dict[str, Any]) -> None:
    """Each wrong address names the field that is wrong."""
    names = {row["name"]: row["refused"] for row in file["envelope_checks"]}
    assert names == {
        "as asked": "",
        "another race": "race_id",
        "another key version": "team_key_version",
        "another team": "team_id",
        "another athlete": "athlete_id",
        "another distance": "distance_id",
        "expired": "expired",
        "an id twice": "duplicate",
    }
    for row in file["envelope_checks"]:
        found = ref.wrong_address(row["envelope"], vectors_1_1.asked(), set(row["seen"]))
        assert found == row["refused"]


def test_an_old_backup_does_not_replace_a_newer_copy(file: dict[str, Any]) -> None:
    """9, 12, 5 is a backup that the server holds back: keep the local copy."""
    rows = {
        (row["backup"], row["server"], row["stored"]): row["replaces"] for row in file["rollback"]
    }
    assert rows == {
        (12, 12, 5): True,
        (9, 12, 5): False,
        (12, 12, 12): False,
        (12, 12, 14): False,
        (13, 12, 5): False,
    }


def test_the_old_audit_key_hands_over_to_the_new_one(file: dict[str, Any]) -> None:
    """The signature fits the new key and the sequence, and nothing else."""
    handover = file["handover"]
    old, new = ref.unb64(handover["old_public_key"]), ref.unb64(handover["public_key"])
    signature = ref.unb64(handover["signature"])
    assert ref.endorsed(old, handover["from_sequence"], new, signature)
    assert not ref.endorsed(old, handover["from_sequence"] + 1, new, signature)
    assert not ref.endorsed(new, handover["from_sequence"], new, signature)
