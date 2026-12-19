"""Routes of the statistics of a team."""

from collections import defaultdict
from datetime import date
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Query
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from skadi.auth.models import User
from skadi.catalog.models import Race
from skadi.deps import App, Db
from skadi.results.models import Result
from skadi.results.statistics import AthleteTotals, Best, Performance, bests, totals
from skadi.scoring.opinions import attendance
from skadi.season.models import Enrollment, TeamRace
from skadi.teams.access import Member

router = APIRouter(prefix="/api/v1/teams/{team_id}/statistics", tags=["results"])


class YearTotals(BaseModel):
    """The participation of the team in one year, also from the import."""

    year: int
    races: int
    starts: int
    # What the team paid, for admins.
    team_cents: int | None


class Statistics(BaseModel):
    """Statistics of a year, or of all years. Best times and years are always complete."""

    athletes: list[AthleteTotals]
    bests: list[Best]
    years: list[YearTotals]


def _performances(db: Session, team_id: UUID) -> list[Performance]:
    """Read every confirmed result."""
    rows = db.execute(
        select(Result, Race, User)
        .join(Race, Race.id == Result.race_id)
        .join(User, User.id == Result.user_id)
        .where(Result.team_id == team_id, Result.confirmed)
        .order_by(Race.start_date)
    )
    found = []
    for row, race, user in rows:
        facts = race.facts
        found.append(
            Performance(
                user_id=user.id,
                alias=user.alias,
                race_id=race.id,
                race_name=facts.name,
                day=race.start_date,
                event_type=facts.event_type,
                km=row.distance_km,
                gain_m=row.elevation_gain_m or 0,
                outcome=row.outcome,
                seconds=row.seconds,
                ranks=(row.overall_rank, row.gender_rank, row.category_rank),
            )
        )
    return found


def _spending(db: Session, team_id: UUID) -> dict[int, int]:
    """Add up what the team paid in each year."""
    rows = db.execute(
        select(Race, Enrollment)
        .join(TeamRace, TeamRace.race_id == Race.id)
        .join(Enrollment, Enrollment.team_race_id == TeamRace.id)
        .where(TeamRace.team_id == team_id, Enrollment.status.in_(("enrolled", "confirmed")))
    )
    spent: defaultdict[int, int] = defaultdict(int)
    for race, row in rows:
        spent[race.start_date.year] += row.team_share_cents
    return spent


def _years(db: Session, team_id: UUID, today: date, admin: bool) -> list[YearTotals]:
    """Count races and starts by year."""
    counts: defaultdict[int, list[int]] = defaultdict(list)
    for years in attendance(db, team_id, today).values():
        for year, count in years.items():
            counts[year].append(count)
    spent = _spending(db, team_id) if admin else {}
    return [
        YearTotals(
            year=year,
            races=len(counts[year]),
            starts=sum(counts[year]),
            team_cents=spent.get(year, 0) if admin else None,
        )
        for year in sorted(counts.keys() | spent.keys())
    ]


@router.get("")
def statistics(
    access: Member, app: App, db: Db, year: Annotated[int | None, Query(ge=2000, le=2100)] = None
) -> Statistics:
    """Return the statistics of the team."""
    items = _performances(db, access.team.id)
    chosen = [item for item in items if year is None or item.day.year == year]
    return Statistics(
        athletes=totals(chosen),
        bests=bests(items),
        years=_years(db, access.team.id, app.now().date(), access.role == "admin"),
    )
