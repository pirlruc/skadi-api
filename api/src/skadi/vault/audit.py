"""Append to the log of an athlete. Each entry is chained to the one before."""

import hashlib
import json
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import UTC
from typing import Literal
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from skadi.auth.models import User
from skadi.deps import Context
from skadi.signing import b64, derive, sign
from skadi.vault.models import AuditEntry

type Action = Literal[
    "requested",
    "shared",
    "opened",
    "exported",
    "revoked",
    "enrolled",
    "expired",
    "rekeyed",
    "refused",
    "merged",
]

_FIRST = "0" * 64
SIGNING_LABEL = "skadi/audit-key/1"


@dataclass(frozen=True)
class Event:
    """What happened to the data of an athlete."""

    athlete_id: UUID
    team_id: UUID
    race_id: UUID
    action: Action
    fields: list[str]
    # Empty when the server acted by itself.
    actor_id: UUID | None = None
    envelope_id: UUID | None = None


def lock_athlete(db: Session, user_id: UUID) -> None:
    """Lock one athlete. Order: team, athletes by id, then their envelopes, then questions."""
    db.execute(select(User.id).where(User.id == user_id).with_for_update(key_share=True))


def lock_athletes(db: Session, user_ids: Iterable[UUID]) -> None:
    """Lock several athletes in ascending order of their ids."""
    ordered = sorted(set(user_ids))
    if ordered:
        db.execute(
            select(User.id)
            .where(User.id.in_(ordered))
            .order_by(User.id)
            .with_for_update(key_share=True)
        )


def record(app: Context, db: Session, event: Event) -> None:
    """Add an event. The lock keeps two requests from using the same number."""
    lock_athlete(db, event.athlete_id)
    last: AuditEntry | None = db.scalar(
        select(AuditEntry)
        .where(AuditEntry.athlete_id == event.athlete_id)
        .order_by(AuditEntry.sequence.desc())
        .limit(1)
    )
    sequence = last.sequence + 1 if last else 1
    entry = _canonical(app, event, sequence)
    previous = last.hash if last else _FIRST
    digest = hashlib.sha256(f"skadi/audit/1\n{previous}\n{entry}".encode()).digest()
    db.add(
        AuditEntry(
            athlete_id=event.athlete_id,
            sequence=sequence,
            entry=entry,
            hash=digest.hex(),
            signature=b64(sign(derive(app.settings, SIGNING_LABEL), digest)),
        )
    )
    db.flush()


def _canonical(app: Context, event: Event, sequence: int) -> str:
    """Write the canonical JSON of an entry."""
    values: dict[str, str | int | None | list[str]] = {
        "sequence": sequence,
        "at": app.now().astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "athlete_id": str(event.athlete_id),
        "team_id": str(event.team_id),
        "actor_id": str(event.actor_id) if event.actor_id else None,
        "action": event.action,
        "race_id": str(event.race_id),
        "envelope_id": str(event.envelope_id) if event.envelope_id else None,
        "fields": sorted(event.fields),
    }
    return json.dumps(values, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
