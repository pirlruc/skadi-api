"""Find races and enrollments of one team."""

from datetime import date
from uuid import UUID

from sqlalchemy import Row, select
from sqlalchemy.orm import Session

from skadi.auth.models import User
from skadi.catalog.models import Race
from skadi.errors import not_found
from skadi.season.models import Enrollment, TeamRace


def find_entry(db: Session, team_id: UUID, race_id: UUID) -> TeamRace | None:
    """Return what a team decided about a race, if it did."""
    row: TeamRace | None = db.scalar(
        select(TeamRace).where(TeamRace.team_id == team_id, TeamRace.race_id == race_id)
    )
    return row


def get_entry(db: Session, team_id: UUID, race_id: UUID) -> tuple[TeamRace, Race]:
    """Return a race in the season of a team."""
    entry = find_entry(db, team_id, race_id)
    if entry is None:
        raise not_found()
    return entry, db.get_one(Race, race_id)


def entries(db: Session, team_id: UUID, first: date, last: date) -> list[Row[TeamRace, Race]]:
    """List the races of a season by date, without the dropped ones."""
    rows = db.execute(
        select(TeamRace, Race)
        .join(Race, Race.id == TeamRace.race_id)
        .where(TeamRace.team_id == team_id, TeamRace.stage != "dropped")
        .where(Race.start_date.between(first, last))
        .order_by(Race.start_date, Race.id)
    )
    return list(rows)


def people(db: Session, entry_ids: list[UUID]) -> list[Row[Enrollment, User]]:
    """List who runs, also who cancelled, by alias."""
    rows = db.execute(
        select(Enrollment, User)
        .join(User, User.id == Enrollment.user_id)
        .where(Enrollment.team_race_id.in_(entry_ids))
        .order_by(User.alias, User.id)
    )
    return list(rows)


def own_enrollment(db: Session, entry: TeamRace, user_id: UUID) -> Enrollment | None:
    """Return the enrollment of one person."""
    row: Enrollment | None = db.scalar(
        select(Enrollment).where(Enrollment.team_race_id == entry.id, Enrollment.user_id == user_id)
    )
    return row


def get_enrollment(db: Session, team_id: UUID, enrollment_id: UUID) -> tuple[Enrollment, TeamRace]:
    """Lock and return an enrollment of a team."""
    row = db.get(Enrollment, enrollment_id, with_for_update=True)
    entry = db.get(TeamRace, row.team_race_id) if row else None
    if row is None or entry is None or entry.team_id != team_id:
        raise not_found()
    return row, entry
