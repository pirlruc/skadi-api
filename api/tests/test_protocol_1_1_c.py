"""The vectors of protocol 1.1, and the reference code that makes them."""

import reference as ref
import vectors_1_1
from vectors_1_1 import committed


def test_an_envelope_is_checked_before_it_is_decrypted() -> None:
    """Each wrong address names the field that is wrong."""
    file = committed()
    names = {row.name: row.refused for row in file.envelope_checks}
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
    for row in file.envelope_checks:
        found = ref.wrong_address(row.envelope, vectors_1_1.asked(), set(row.seen))
        assert found == row.refused


def test_an_old_backup_does_not_replace_a_newer_copy() -> None:
    """9, 12, 5 is a backup that the server holds back: keep the local copy."""
    file = committed()
    rows = {(row.backup, row.server, row.stored): row.replaces for row in file.rollback}
    assert rows == {
        (12, 12, 5): True,
        (9, 12, 5): False,
        (12, 12, 12): False,
        (12, 12, 14): False,
        (13, 12, 5): False,
    }
