"""Delete envelopes and write down why."""

from collections.abc import Iterable
from uuid import UUID

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from skadi.deps import Context
from skadi.vault.audit import Action, Event, record
from skadi.vault.models import DataRequest, Envelope


def event_of(row: Envelope, action: Action, actor_id: UUID | None) -> Event:
    """Describe something that happened to an envelope."""
    return Event(
        athlete_id=row.user_id,
        team_id=row.team_id,
        race_id=row.race_id,
        action=action,
        fields=row.fields,
        actor_id=actor_id,
        envelope_id=row.id,
    )


def drop(
    app: Context, db: Session, rows: Iterable[Envelope], action: Action, actor_id: UUID | None
) -> None:
    """Delete envelopes. The order by athlete keeps two transactions from blocking each other."""
    for row in sorted(rows, key=lambda row: row.user_id):
        record(app, db, event_of(row, action, actor_id))
        db.delete(row)
    db.flush()


def close(
    app: Context, db: Session, enrollment_id: UUID, action: Action, actor_id: UUID | None
) -> None:
    """End the sharing for one enrollment: its envelope and an open question."""
    rows = db.scalars(select(Envelope).where(Envelope.enrollment_id == enrollment_id))
    drop(app, db, rows.all(), action, actor_id)
    db.execute(delete(DataRequest).where(DataRequest.enrollment_id == enrollment_id))


def expire(app: Context, db: Session, _payload: dict[str, str]) -> None:
    """Delete what reached its end."""
    now = app.now()
    rows = db.scalars(select(Envelope).where(Envelope.expires_at <= now))
    drop(app, db, rows.all(), "expired", None)
    db.execute(delete(DataRequest).where(DataRequest.expires_at <= now))
