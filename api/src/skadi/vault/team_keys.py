"""The key pair of a team. The server sees the public half and sealed copies of the other."""

from datetime import timedelta
from uuid import UUID

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from skadi.deps import Context
from skadi.season.models import Enrollment, TeamRace
from skadi.vault.drops import close, drop
from skadi.vault.models import DataRequest, Envelope, TeamKey, TeamKeyWrap

_ASK_AGAIN = timedelta(days=7)


def newest_key(db: Session, team_id: UUID) -> TeamKey | None:
    """Return the latest version, also when it is retired."""
    row: TeamKey | None = db.scalar(
        select(TeamKey).where(TeamKey.team_id == team_id).order_by(TeamKey.version.desc()).limit(1)
    )
    return row


def retire(app: Context, db: Session, team_id: UUID) -> None:
    """Stop using the key. Every open envelope becomes a question to its athlete."""
    key = newest_key(db, team_id)
    if key is None or key.retired_at is not None:
        return
    key.retired_at = app.now()
    rows = db.scalars(select(Envelope).where(Envelope.team_id == team_id)).all()
    for row in rows:
        db.add(
            DataRequest(
                enrollment_id=row.enrollment_id,
                team_id=team_id,
                fields=row.fields,
                expires_at=app.now() + _ASK_AGAIN,
            )
        )
    drop(app, db, rows, "rekeyed", None)
    db.execute(delete(TeamKeyWrap).where(TeamKeyWrap.team_id == team_id))


def member_left(app: Context, db: Session, team_id: UUID, user_id: UUID, role: str) -> None:
    """End what a former member shares, and what a former admin can read."""
    rows = db.scalars(
        select(Enrollment)
        .join(TeamRace, TeamRace.id == Enrollment.team_race_id)
        .where(TeamRace.team_id == team_id, Enrollment.user_id == user_id)
        .where(Enrollment.status.in_(("interested", "approved")))
    )
    for row in rows:
        close(app, db, row.id, "revoked", user_id)
        row.status = "cancelled"
    if role == "admin":
        retire(app, db, team_id)
