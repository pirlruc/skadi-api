"""Find races. Every query is limited to what one team may see."""

from datetime import date
from uuid import UUID

from sqlalchemy import ColumnElement, or_, select
from sqlalchemy.orm import Session

from skadi.catalog.models import Race
from skadi.errors import not_found


def visible(team_id: UUID) -> ColumnElement[bool]:
    """Match the races of the calendar and the own races of a team."""
    return or_(Race.source_id.is_not(None), Race.team_id == team_id)


def races_between(db: Session, team_id: UUID, first: date, last: date | None) -> list[Race]:
    """List the races of a period by date."""
    query = select(Race).where(visible(team_id), Race.start_date >= first)
    if last is not None:
        query = query.where(Race.start_date <= last)
    query = query.where(Race.withdrawn.is_(False)).order_by(Race.start_date, Race.id)
    return list(db.scalars(query))


def get_race(db: Session, team_id: UUID, race_id: UUID) -> Race:
    """Return a race that the team may see."""
    race: Race | None = db.scalar(select(Race).where(visible(team_id), Race.id == race_id))
    if race is None:
        raise not_found()
    return race


def own_race(db: Session, team_id: UUID, race_id: UUID) -> Race:
    """Return a race that the team added itself."""
    race = get_race(db, team_id, race_id)
    if race.team_id != team_id:
        raise not_found()
    return race
