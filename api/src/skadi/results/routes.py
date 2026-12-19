"""Routes of results. A browser reads the result list and sends only the rows of the team."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter
from pydantic import Field
from sqlalchemy import select

from skadi.auth.models import User
from skadi.catalog.models import Race
from skadi.catalog.queries import get_race
from skadi.deps import App, Db
from skadi.errors import ApiError
from skadi.fields import Body
from skadi.notices.notify import notify
from skadi.results.entry import Entry, MatchedEntry, ResultView, check_entry, fill, result_view
from skadi.results.models import Result
from skadi.teams.access import Admin, Member
from skadi.teams.queries import lock_team, members_with

router = APIRouter(prefix="/api/v1/teams/{team_id}", tags=["results"])


class Batch(Body):
    """The matched rows of one race."""

    rows: Annotated[list[MatchedEntry], Field(min_length=1, max_length=300)]


def _finished_race(app: App, db: Db, team_id: UUID, race_id: UUID) -> Race:
    """Return a race that has started."""
    race = get_race(db, team_id, race_id)
    if race.start_date > app.now().date():
        raise ApiError(409, "not_over", "A prova ainda não aconteceu.")
    return race


def _save(app: App, db: Db, race: Race, team_id: UUID, user_id: UUID, entry: Entry) -> Result:
    """Create or replace the result of one athlete."""
    check_entry(entry)
    row: Result | None = db.scalar(
        select(Result).where(
            Result.team_id == team_id, Result.race_id == race.id, Result.user_id == user_id
        )
    )
    if row is None:
        row = Result(team_id=team_id, race_id=race.id, user_id=user_id, created_at=app.now())
        db.add(row)
    fill(row, entry)
    return row


@router.get("/races/{race_id}/results")
def race_results(race_id: UUID, access: Member, db: Db) -> list[ResultView]:
    """List the results of a race, best first. Open matches are only for admins and the athlete."""
    race = get_race(db, access.team.id, race_id)
    rows = db.execute(
        select(Result, User)
        .join(User, User.id == Result.user_id)
        .where(Result.team_id == access.team.id, Result.race_id == race.id)
        .order_by(Result.distance_km.desc(), Result.seconds.nulls_last(), User.alias)
    )
    return [
        result_view(row, user)
        for row, user in rows
        if row.confirmed or access.role == "admin" or user.id == access.user.id
    ]


@router.put("/races/{race_id}/results/me")
def enter_own(race_id: UUID, body: Entry, access: Member, app: App, db: Db) -> ResultView:
    """Enter the own result by hand."""
    lock_team(db, access.team.id)
    race = _finished_race(app, db, access.team.id, race_id)
    row = _save(app, db, race, access.team.id, access.user.id, body)
    row.confirmed = True
    db.commit()
    return result_view(row, access.user)


@router.post("/races/{race_id}/results", status_code=204)
def enter_matches(race_id: UUID, body: Batch, access: Admin, app: App, db: Db) -> None:
    """Store the matched rows, and ask athletes about the unsure ones."""
    lock_team(db, access.team.id)
    race = _finished_race(app, db, access.team.id, race_id)
    members = {row.user_id for row in members_with(db, access.team.id)}
    for entry in body.rows:
        if entry.user_id not in members:
            raise ApiError(422, "not_a_member", "Um dos atletas não está na equipa.")
        row = _save(app, db, race, access.team.id, entry.user_id, entry)
        row.confirmed = entry.confirmed
        if not entry.confirmed:
            about = app.now().isoformat()
            people = [entry.user_id]
            notify(db, app.now(), people, "result_match", access.team.id, race.id, about)
    db.commit()
