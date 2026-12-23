"""Routes for athletes: what teams ask for."""

from datetime import datetime
from uuid import UUID

from fastapi import APIRouter
from pydantic import BaseModel
from sqlalchemy import select

from skadi.auth.caller import Caller
from skadi.deps import App, Db
from skadi.errors import not_found
from skadi.season.models import Enrollment, TeamRace
from skadi.vault.audit import Event, lock_athlete, record
from skadi.vault.models import DataRequest

router = APIRouter(prefix="/api/v1/me/questions", tags=["vault"])


class QuestionView(BaseModel):
    """A team asks for some fields."""

    id: UUID
    team_id: UUID
    race_id: UUID
    distance_id: UUID | None
    fields: list[str]
    expires_at: datetime


@router.get("")
def questions(caller: Caller, app: App, db: Db) -> list[QuestionView]:
    """List the open questions of every team."""
    rows = db.execute(
        select(DataRequest, Enrollment, TeamRace)
        .join(Enrollment, Enrollment.id == DataRequest.enrollment_id)
        .join(TeamRace, TeamRace.id == Enrollment.team_race_id)
        .where(Enrollment.user_id == caller.user.id, DataRequest.expires_at > app.now())
        .order_by(DataRequest.expires_at)
    )
    return [
        QuestionView(
            id=request.id,
            team_id=entry.team_id,
            race_id=entry.race_id,
            distance_id=row.distance_id,
            fields=request.fields,
            expires_at=request.expires_at,
        )
        for request, row, entry in rows
    ]


@router.delete("/{question_id}", status_code=204)
def refuse(question_id: UUID, caller: Caller, app: App, db: Db) -> None:
    """Say no to a question."""
    request = db.get(DataRequest, question_id)
    row = db.get(Enrollment, request.enrollment_id) if request else None
    if request is None or row is None or row.user_id != caller.user.id:
        raise not_found()
    lock_athlete(db, row.user_id)
    request = db.get(DataRequest, question_id, with_for_update=True, populate_existing=True)
    if request is None:
        raise not_found()
    entry = db.get_one(TeamRace, row.team_race_id)
    event = Event(
        row.user_id, entry.team_id, entry.race_id, "refused", request.fields, caller.user.id
    )
    record(app, db, event)
    db.delete(request)
    db.commit()
