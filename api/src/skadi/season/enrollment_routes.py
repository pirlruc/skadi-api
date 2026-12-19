"""Routes for admins: the enrollments of the team and their costs."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter
from pydantic import BaseModel, Field

from skadi.auth.models import User
from skadi.catalog.models import Race
from skadi.deps import App, Db
from skadi.fields import Body
from skadi.season.ledger import share_cost
from skadi.season.progress import move
from skadi.season.queries import get_enrollment, get_entry, people
from skadi.season.views import EnrollmentView, Payment, Status, enrollment_view
from skadi.teams.access import Admin
from skadi.vault.sharing import sharing_of

router = APIRouter(prefix="/api/v1/teams/{team_id}", tags=["season"])

Cents = Annotated[int, Field(ge=0, le=10_000_000)]


class EnrollmentChange(BaseModel, extra="forbid"):
    """Only the fields that are sent change. An empty price or share goes back to the rule."""

    status: Status | None = None
    payment: Payment | None = None
    actual_price_cents: Cents | None = None
    team_share_cents: Cents | None = None
    bib: Annotated[str, Field(max_length=12)] | None = None


class Progress(Body):
    """Move several enrollments at once."""

    enrollment_ids: Annotated[list[UUID], Field(min_length=1, max_length=200)]
    status: Status


@router.get("/season/{race_id}/enrollments")
def enrollments(race_id: UUID, access: Admin, app: App, db: Db) -> list[EnrollmentView]:
    """List everybody who signed up for a race."""
    entry, race = get_entry(db, access.team.id, race_id)
    facts, now = race.facts, app.now()
    rows = people(db, [entry.id])
    sharing = sharing_of(db, [row.id for row, _ in rows])
    return [enrollment_view(row, user, facts, now, sharing) for row, user in rows]


@router.patch("/enrollments/{enrollment_id}")
def change(
    enrollment_id: UUID, body: EnrollmentChange, access: Admin, app: App, db: Db
) -> EnrollmentView:
    """Change the state, the costs, or the bib number."""
    row, entry = get_enrollment(db, access.team.id, enrollment_id)
    race, sent = db.get_one(Race, entry.race_id), body.model_fields_set
    if body.status is not None:
        move(app, db, access, race, row, body.status)
    if "actual_price_cents" in sent:
        row.actual_price_cents = body.actual_price_cents
    if "team_share_cents" in sent:
        row.team_share_fixed = body.team_share_cents is not None
        row.team_share_cents = body.team_share_cents or 0
    if "bib" in sent:
        row.bib = body.bib or None
    row.payment = body.payment or row.payment
    share_cost(row, entry)
    db.commit()
    sharing = sharing_of(db, [row.id])
    return enrollment_view(row, db.get_one(User, row.user_id), race.facts, app.now(), sharing)


@router.post("/enrollments/progress", status_code=204)
def progress(body: Progress, access: Admin, app: App, db: Db) -> None:
    """Move several enrollments, or none of them when one cannot move."""
    for enrollment_id in sorted(body.enrollment_ids):
        row, entry = get_enrollment(db, access.team.id, enrollment_id)
        move(app, db, access, db.get_one(Race, entry.race_id), row, body.status)
        share_cost(row, entry)
    db.commit()
