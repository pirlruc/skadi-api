"""What a season costs the team and each athlete."""

from collections import defaultdict
from datetime import date
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Query
from pydantic import BaseModel

from skadi.auth.models import User
from skadi.deps import Db
from skadi.season.ledger import athlete_share, price_of
from skadi.season.models import Enrollment
from skadi.season.queries import entries, people
from skadi.teams.access import Admin

router = APIRouter(prefix="/api/v1/teams/{team_id}/budget", tags=["season"])


class Total(BaseModel):
    """Sums in cents of a race or an athlete."""

    id: UUID
    name: str
    enrollments: int
    total_cents: int
    team_cents: int
    athlete_cents: int
    # Part of the team share that is not settled yet.
    pending_cents: int


class Budget(BaseModel):
    """The costs of a year."""

    races: list[Total]
    athletes: list[Total]


def _total(ident: UUID, name: str, rows: list[Enrollment]) -> Total:
    """Add up some enrollments."""
    return Total(
        id=ident,
        name=name,
        enrollments=len(rows),
        total_cents=sum(price_of(row) for row in rows),
        team_cents=sum(row.team_share_cents for row in rows),
        athlete_cents=sum(athlete_share(row) for row in rows),
        pending_cents=sum(row.team_share_cents for row in rows if row.payment == "pending"),
    )


@router.get("")
def budget(access: Admin, db: Db, year: Annotated[int, Query(ge=2000, le=2100)]) -> Budget:
    """Add up the approved, enrolled, and confirmed enrollments of a year."""
    races = entries(db, access.team.id, date(year, 1, 1), date(year, 12, 31))
    by_race: defaultdict[UUID, list[Enrollment]] = defaultdict(list)
    by_person: defaultdict[UUID, list[Enrollment]] = defaultdict(list)
    athletes: dict[UUID, User] = {}
    for row, user in people(db, [entry.id for entry, _ in races]):
        if row.status not in ("interested", "cancelled"):
            by_race[row.team_race_id].append(row)
            by_person[user.id].append(row)
            athletes[user.id] = user
    return Budget(
        races=[
            _total(race.id, race.facts.name, by_race[entry.id])
            for entry, race in races
            if entry.id in by_race
        ],
        athletes=[_total(user.id, user.alias, by_person[user.id]) for user in athletes.values()],
    )
