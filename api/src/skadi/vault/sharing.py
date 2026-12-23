"""Questions to athletes, and the state of their answers."""

from dataclasses import dataclass, field
from datetime import datetime, timedelta
from uuid import UUID, uuid4

from sqlalchemy import Row, select, text
from sqlalchemy.orm import Session

from skadi.auth.models import User
from skadi.deps import Context
from skadi.notices.notify import notify
from skadi.season.models import Enrollment, TeamRace
from skadi.vault.audit import Event, lock_athlete, record
from skadi.vault.models import DataRequest, Envelope

ANSWER_TIME = timedelta(hours=72)
ASK_AGAIN = timedelta(days=7)


@dataclass(frozen=True)
class Sharing:
    """Whether the data for an enrollment can be read."""

    state: str = "missing"
    expires_at: datetime | None = None
    fields: list[str] = field(default_factory=list)


def sharing_of(db: Session, enrollment_ids: list[UUID]) -> dict[UUID, Sharing]:
    """Return the state of each enrollment that has an envelope or a question."""
    asked = db.scalars(select(DataRequest).where(DataRequest.enrollment_id.in_(enrollment_ids)))
    states = {
        row.enrollment_id: Sharing("awaiting_approval", row.expires_at, row.fields) for row in asked
    }
    ready = db.scalars(select(Envelope).where(Envelope.enrollment_id.in_(enrollment_ids)))
    return states | {
        row.enrollment_id: Sharing("ready", row.expires_at, row.fields) for row in ready
    }


def open_questions(db: Session, team_id: UUID) -> list[Row[DataRequest, Enrollment, TeamRace]]:
    """List the questions of a team without an answer."""
    rows = db.execute(
        select(DataRequest, Enrollment, TeamRace)
        .join(Enrollment, Enrollment.id == DataRequest.enrollment_id)
        .join(TeamRace, TeamRace.id == Enrollment.team_race_id)
        .where(DataRequest.team_id == team_id)
        .order_by(Enrollment.user_id)
    )
    return list(rows)


def ask_again(app: Context, db: Session, team_id: UUID, version: int) -> None:
    """Tell athletes with an open question that there is a new key."""
    for _, enrollment, entry in open_questions(db, team_id):
        about = f"{enrollment.id}:{version}"
        people = [enrollment.user_id]
        notify(db, app.now(), people, "share_again", team_id, entry.race_id, about)


_REASK = text(
    """
    INSERT INTO data_requests (id, enrollment_id, team_id, fields, expires_at)
    VALUES (:id, :enrollment_id, :team_id, CAST(:fields AS text[]), :expires_at)
    ON CONFLICT (enrollment_id) DO UPDATE SET
        team_id = EXCLUDED.team_id,
        fields = CASE WHEN data_requests.expires_at <= :now THEN EXCLUDED.fields ELSE ARRAY(
            SELECT DISTINCT name FROM unnest(data_requests.fields || EXCLUDED.fields) AS name
            ORDER BY name) END,
        expires_at = GREATEST(data_requests.expires_at, EXCLUDED.expires_at)
    """
)


def reask(db: Session, row: Envelope, now: datetime) -> None:
    """Turn a dropped envelope into a question, or add its fields to the one that is open."""
    db.execute(
        _REASK,
        {
            "id": uuid4(),
            "enrollment_id": row.enrollment_id,
            "team_id": row.team_id,
            "fields": sorted(row.fields),
            "expires_at": now + ASK_AGAIN,
            "now": now,
        },
    )


def ask(
    app: Context, db: Session, admin: User, entry: TeamRace, row: Enrollment, fields: list[str]
) -> None:
    """Ask an athlete for some fields. A new question replaces the old one."""
    lock_athlete(db, row.user_id)
    old = db.scalars(
        select(DataRequest).where(DataRequest.enrollment_id == row.id).with_for_update()
    ).one_or_none()
    request = old or DataRequest(enrollment_id=row.id, team_id=entry.team_id)
    request.fields, request.expires_at = sorted(fields), app.now() + ANSWER_TIME
    db.add(request)
    db.flush()
    record(
        app,
        db,
        Event(row.user_id, entry.team_id, entry.race_id, "requested", request.fields, admin.id),
    )
    about = app.now().isoformat()
    notify(db, app.now(), [row.user_id], "data_requested", entry.team_id, entry.race_id, about)
