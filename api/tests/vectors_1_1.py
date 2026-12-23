"""Fixed inputs of the vectors of protocol 1.1. Run `python tests/vectors_1_1.py` from api/ once.

It reuses the identifiers and the scalars of version 1, so a client loads both files together.
`v1.json` and `vectors.py` never change.
"""

import json
from pathlib import Path

from pydantic import BaseModel

import reference as ref
import vectors

TARGET = Path(__file__).resolve().parents[2] / "protocol" / "vectors" / "v1.1.json"
NOW = "2027-02-01T10:00:00Z"
OTHER = "0b4d6c1e-7a52-4c3f-9a10-0000000000ff"
_Row = dict[str, object]


def asked() -> dict[str, str | int]:
    """Return what a client asked for when it fetched the envelope of the example."""
    return {
        "team_id": vectors.TEAM,
        "team_key_version": 2,
        "race_id": vectors.RACE,
        "athlete_id": vectors.ATHLETE,
        "distance_id": vectors.DISTANCE,
        "now": NOW,
    }


def envelope(**changes: str | int) -> dict[str, str | int]:
    """Return the envelope of the example, with optional wrong values."""
    return {
        "id": vectors.ENVELOPE,
        "team_id": vectors.TEAM,
        "team_key_version": 2,
        "race_id": vectors.RACE,
        "athlete_id": vectors.ATHLETE,
        "distance_id": vectors.DISTANCE,
        "expires_at": vectors.EXPIRES,
        **changes,
    }


def _user_key() -> dict[str, str]:
    """Fingerprint of the public key of the example admin."""
    public = ref.public_bytes(ref.private_key(0x5EED0001))
    return {
        "user_id": vectors.ADMIN,
        "public_key": ref.b64(public),
        "fingerprint": ref.user_fingerprint(vectors.ADMIN, public),
    }


def _key_match() -> list[_Row]:
    """Four opened team keys against the key that the server lists."""
    team, other = vectors.team_key(), ref.private_key(0x5EED0001)
    listed = ref.public_bytes(team)
    wrong = {
        "listed key of another pair": ref.public_bytes(other),
        "point that is not on the curve": listed[:-1] + bytes([listed[-1] ^ 1]),
        "key without its tag byte": listed[1:],
    }
    rows: list[_Row] = [
        {
            "name": "the listed key",
            "private_key": ref.b64(ref.pkcs8(team)),
            "listed": ref.b64(listed),
        }
    ]
    rows += [
        {"name": name, "private_key": ref.b64(ref.pkcs8(team)), "listed": ref.b64(key)}
        for name, key in wrong.items()
    ]
    for row in rows:
        row["accepted"] = ref.holds(team, ref.unb64(str(row["listed"])))
    return rows


def _envelope_checks() -> list[_Row]:
    """Envelopes that a client has to accept or refuse before it decrypts."""
    cases: list[tuple[str, dict[str, str | int], set[str]]] = [
        ("as asked", envelope(), set()),
        ("another race", envelope(race_id=OTHER), set()),
        ("another key version", envelope(team_key_version=1), set()),
        ("another team", envelope(team_id=OTHER), set()),
        ("another athlete", envelope(athlete_id=OTHER), set()),
        ("another distance", envelope(distance_id=OTHER), set()),
        ("expired", envelope(expires_at="2027-02-01T10:00:00Z"), set()),
        ("an id twice", envelope(), {vectors.ENVELOPE}),
    ]
    return [
        {
            "name": name,
            "envelope": item,
            "seen": sorted(seen),
            "refused": ref.wrong_address(item, asked(), seen),
        }
        for name, item, seen in cases
    ]


def _rollback() -> list[_Row]:
    """Backup revision, server revision, stored revision, and what to do."""
    cases = [(12, 12, 5), (9, 12, 5), (12, 12, 12), (12, 12, 14), (13, 12, 5)]
    return [
        {"backup": b, "server": s, "stored": t, "replaces": ref.rollback_replaces(b, s, t)}
        for b, s, t in cases
    ]


def _handover() -> dict[str, str | int]:
    """The audit key of version 1 hands over to another key."""
    old, new = ref.private_key(0x5EED0004), ref.private_key(0x5EED0005)
    public = ref.public_bytes(new)
    return {
        "old_public_key": ref.b64(ref.public_bytes(old)),
        "public_key": ref.b64(public),
        "from_sequence": 2,
        "signature": ref.b64(ref.endorse(old, 2, public)),
    }


class UserKey(BaseModel):
    """Fingerprint of the key of a user."""

    user_id: str
    public_key: str
    fingerprint: str


class Match(BaseModel):
    """An opened team key against the listed key."""

    name: str
    private_key: str
    listed: str
    accepted: bool


class Check(BaseModel):
    """An envelope and the reason to refuse it."""

    name: str
    envelope: dict[str, str | int]
    seen: list[str]
    refused: str


class Rollback(BaseModel):
    """Three revisions and the decision."""

    backup: int
    server: int
    stored: int
    replaces: bool


class Handover(BaseModel):
    """A signed change of the audit key."""

    old_public_key: str
    public_key: str
    from_sequence: int
    signature: str


class File(BaseModel):
    """The parts of the file that the tests open."""

    user_key: UserKey
    key_match: list[Match]
    envelope_checks: list[Check]
    rollback: list[Rollback]
    handover: Handover


def committed() -> File:
    """Read the committed vectors."""
    return File.model_validate_json(TARGET.read_bytes())


def build() -> dict[str, object]:
    """Compute every vector."""
    return {
        "ids": {"other": OTHER, "now": NOW},
        "user_key": _user_key(),
        "key_match": _key_match(),
        "envelope_checks": _envelope_checks(),
        "rollback": _rollback(),
        "handover": _handover(),
    }


if __name__ == "__main__":
    TARGET.write_text(json.dumps(build(), indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
