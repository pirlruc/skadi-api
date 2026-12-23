"""Routes for admins: ask for data and fetch envelopes. Their browser decrypts."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter
from pydantic import Field
from sqlalchemy import select

from skadi.deps import App, Db
from skadi.errors import ApiError
from skadi.fields import Body
from skadi.season.queries import get_enrollment
from skadi.teams.access import Admin
from skadi.teams.queries import lock_team
from skadi.vault.audit import lock_athletes, record
from skadi.vault.documents import EnvelopeBody, FieldNames, Sealed
from skadi.vault.drops import event_of, lock_envelopes
from skadi.vault.models import Envelope
from skadi.vault.sharing import ask

router = APIRouter(prefix="/api/v1/teams/{team_id}/envelopes", tags=["vault"])

Ids = Annotated[list[UUID], Field(min_length=1, max_length=200)]


class Question(Body):
    """Ask several athletes for the same fields."""

    enrollment_ids: Ids
    fields: FieldNames


class Chosen(Body):
    """Some enrollments."""

    enrollment_ids: Ids


@router.post("/ask", status_code=204)
def ask_athletes(body: Question, access: Admin, app: App, db: Db) -> None:
    """Ask athletes to share fields for a race."""
    lock_team(db, access.team.id)
    found = [get_enrollment(db, access.team.id, ident) for ident in set(body.enrollment_ids)]
    for row, entry in sorted(found, key=lambda pair: pair[0].user_id):
        if row.status not in ("interested", "approved"):
            raise ApiError(409, "not_needed", "Uma destas inscrições já não precisa de dados.")
        ask(app, db, access.user, entry, row, list(body.fields))
    db.commit()


def _chosen(db: Db, team_id: UUID, ids: list[UUID]) -> list[Envelope]:
    """Find the envelopes of some enrollments, in the order that the log locks."""
    return list(
        db.scalars(
            select(Envelope)
            .where(Envelope.team_id == team_id, Envelope.enrollment_id.in_(ids))
            .order_by(Envelope.user_id)
        )
    )


@router.post("/open")
def open_envelopes(body: Chosen, access: Admin, app: App, db: Db) -> list[EnvelopeBody]:
    """Send envelopes to an admin. The log of each athlete says who got it."""
    lock_team(db, access.team.id)
    now = app.now()
    chosen = _chosen(db, access.team.id, body.enrollment_ids)
    lock_athletes(db, [row.user_id for row in chosen])
    locked = lock_envelopes(db, (row.id for row in chosen))
    rows = [row for row in locked if row.expires_at > now]
    for row in rows:
        row.opened_at = row.opened_at or now
        record(app, db, event_of(row, "opened", access.user.id))
    db.commit()
    return [
        EnvelopeBody.model_validate(
            {
                "id": row.id,
                "team_id": row.team_id,
                "team_key_version": row.key_version,
                "race_id": row.race_id,
                "distance_id": row.distance_id,
                "athlete_id": row.user_id,
                "fields": row.fields,
                "expires_at": row.expires_at,
                "sealed": Sealed.model_validate_json(row.sealed),
            }
        )
        for row in rows
    ]


@router.post("/exported", status_code=204)
def report_export(body: Chosen, access: Admin, app: App, db: Db) -> None:
    """Write down that the browser of an admin made a file. The server cannot prove it."""
    lock_team(db, access.team.id)
    for row in _chosen(db, access.team.id, body.enrollment_ids):
        record(app, db, event_of(row, "exported", access.user.id))
    db.commit()
