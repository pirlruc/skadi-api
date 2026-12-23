"""Delete envelopes and write down why."""

from collections import defaultdict
from collections.abc import Iterable
from uuid import UUID

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from skadi.deps import Context
from skadi.season.models import Enrollment
from skadi.vault.audit import Action, Event, lock_athlete, record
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


def lock_envelopes(db: Session, ids: Iterable[UUID]) -> list[Envelope]:
    """Lock envelopes by id and read them again. The ones deleted since are not returned."""
    found = db.scalars(
        select(Envelope)
        .where(Envelope.id.in_(list(ids)))
        .order_by(Envelope.user_id, Envelope.id)
        .with_for_update()
        .execution_options(populate_existing=True)
    )
    return list(found)


def drop(
    app: Context, db: Session, rows: Iterable[Envelope], action: Action, actor_id: UUID | None
) -> None:
    """Delete envelopes, athlete by athlete in ascending order, so two transactions cannot cross."""
    by_athlete: dict[UUID, list[UUID]] = defaultdict(list)
    for row in rows:
        by_athlete[row.user_id].append(row.id)
    for user_id in sorted(by_athlete):
        lock_athlete(db, user_id)
        for row in lock_envelopes(db, by_athlete[user_id]):
            record(app, db, event_of(row, action, actor_id))
            db.delete(row)
    db.flush()


def close(
    app: Context, db: Session, enrollment_id: UUID, action: Action, actor_id: UUID | None
) -> None:
    """End the sharing for one enrollment: its envelope and an open question."""
    user_id = db.scalar(select(Enrollment.user_id).where(Enrollment.id == enrollment_id))
    if user_id is None:
        return
    lock_athlete(db, user_id)
    rows = db.scalars(select(Envelope).where(Envelope.enrollment_id == enrollment_id))
    drop(app, db, rows.all(), action, actor_id)
    db.execute(delete(DataRequest).where(DataRequest.enrollment_id == enrollment_id))


def expire(app: Context, db: Session, _payload: dict[str, str]) -> None:
    """Delete what reached its end, athlete by athlete."""
    now = app.now()
    envelopes = db.scalars(select(Envelope).where(Envelope.expires_at <= now)).all()
    asked = db.execute(
        select(DataRequest.id, Enrollment.user_id)
        .join(Enrollment, Enrollment.id == DataRequest.enrollment_id)
        .where(DataRequest.expires_at <= now)
    ).all()
    questions: dict[UUID, list[UUID]] = defaultdict(list)
    for ident, user_id in asked:
        questions[user_id].append(ident)
    for user_id in sorted({row.user_id for row in envelopes} | questions.keys()):
        lock_athlete(db, user_id)
        drop(app, db, [row for row in envelopes if row.user_id == user_id], "expired", None)
        db.execute(
            delete(DataRequest).where(
                DataRequest.id.in_(questions[user_id]), DataRequest.expires_at <= now
            )
        )
