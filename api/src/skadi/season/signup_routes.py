"""Routes for athletes: sign up for a race, change the distance, or leave."""

from datetime import datetime
from uuid import UUID

from fastapi import APIRouter

from skadi.catalog.facts import Facts
from skadi.deps import App, Db
from skadi.errors import ApiError, not_found
from skadi.fields import Body
from skadi.season.ledger import share_cost, take_quote
from skadi.season.models import Enrollment, TeamRace
from skadi.season.queries import get_entry, own_enrollment
from skadi.season.views import EnrollmentView, enrollment_view
from skadi.teams.access import Member
from skadi.teams.queries import lock_team
from skadi.vault.drops import close
from skadi.vault.sharing import sharing_of

router = APIRouter(prefix="/api/v1/teams/{team_id}/season/{race_id}/me", tags=["season"])

_OPEN = ("interested", "approved", "cancelled")


class Signup(Body):
    """Which distance, and whether the federated price applies."""

    # Leave it out while the organizer has not announced the distances.
    distance_id: UUID | None = None
    federated: bool = False


def _check_open(entry: TeamRace, facts: Facts, now: datetime) -> None:
    """Refuse a race that the team does not offer now."""
    if entry.stage != "selected":
        raise ApiError(409, "not_selected", "A equipa ainda não escolheu esta prova.")
    if facts.status in ("cancelled", "completed"):
        raise ApiError(409, "race_over", "Esta prova já não aceita inscrições.")
    if entry.deadline is not None and now > entry.deadline:
        raise ApiError(409, "deadline_passed", "O prazo da equipa já terminou.")


def _distance_name(entry: TeamRace, facts: Facts, distance_id: UUID | None) -> str:
    """Return the name of an allowed distance."""
    offered = [
        item
        for item in facts.active_distances()
        if not entry.distance_ids or item.id in entry.distance_ids
    ]
    if distance_id is None and not offered:
        return ""
    for item in offered:
        if item.id == distance_id:
            return item.name
    raise ApiError(422, "unknown_distance", "Escolhe uma das distâncias da equipa.")


def _check_mine(row: Enrollment) -> None:
    """After the organizer has the enrollment, only an admin can change it."""
    if row.status not in _OPEN:
        raise ApiError(409, "already_enrolled", "Já tens inscrição. Fala com a equipa.")


@router.put("")
def sign_up(race_id: UUID, body: Signup, access: Member, app: App, db: Db) -> EnrollmentView:
    """Sign up, or change the distance."""
    lock_team(db, access.team.id)
    entry, race = get_entry(db, access.team.id, race_id)
    facts, now = race.facts, app.now()
    _check_open(entry, facts, now)
    name = _distance_name(entry, facts, body.distance_id)
    row = own_enrollment(db, entry, access.user.id)
    if row is None:
        row = Enrollment(
            team_race_id=entry.id,
            user_id=access.user.id,
            created_at=now,
            updated_at=now,
            distance_name=name,
            federated=body.federated,
            status="cancelled",
            payment="pending",
            tier_name="",
            team_share_cents=0,
            team_share_fixed=False,
        )
        db.add(row)
        db.flush()
    _check_mine(row)
    if row.status == "cancelled" or row.distance_id != body.distance_id:
        # An envelope names its distance, so it cannot follow the change.
        close(app, db, row.id, "revoked", access.user.id)
        row.status = "interested"
    row.distance_id, row.distance_name = body.distance_id, name
    row.federated, row.updated_at = body.federated, now
    take_quote(row, facts, now)
    share_cost(row, entry)
    db.commit()
    return enrollment_view(row, access.user, facts, now, sharing_of(db, [row.id]))


@router.delete("", status_code=204)
def leave(race_id: UUID, access: Member, app: App, db: Db) -> None:
    """Give up before the team enrolls the athlete."""
    lock_team(db, access.team.id)
    entry, _ = get_entry(db, access.team.id, race_id)
    row = own_enrollment(db, entry, access.user.id)
    if row is None:
        raise not_found()
    _check_mine(row)
    close(app, db, row.id, "revoked", access.user.id)
    row.status, row.updated_at = "cancelled", app.now()
    db.commit()
