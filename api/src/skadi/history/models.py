"""Table of past races."""

from datetime import datetime

from sqlalchemy import CheckConstraint, UniqueConstraint
from sqlalchemy.orm import Mapped

from skadi.models import Base, Key, TeamRef


class PastRace(Base):
    """One imported line: a race, a year, and how many went."""

    __tablename__ = "past_races"
    __table_args__ = (
        UniqueConstraint("team_id", "year", "name"),
        CheckConstraint("athletes >= 0", name="athletes"),
        CheckConstraint("rating between 1 and 5", name="rating"),
    )

    id: Mapped[Key]
    team_id: Mapped[TeamRef]
    year: Mapped[int]
    name: Mapped[str]
    athletes: Mapped[int]
    distances: Mapped[str]
    rating: Mapped[float | None]
    notes: Mapped[str]
    series_key: Mapped[str | None]
    # False while a person has to choose the series.
    settled: Mapped[bool]
    created_at: Mapped[datetime]
