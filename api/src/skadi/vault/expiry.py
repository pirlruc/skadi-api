"""Delete what reached its end, athlete by athlete."""

from collections import defaultdict
from uuid import UUID

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from skadi.deps import Context
from skadi.season.models import Enrollment
from skadi.vault.audit import lock_athlete
from skadi.vault.drops import drop
from skadi.vault.models import DataRequest, Envelope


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
