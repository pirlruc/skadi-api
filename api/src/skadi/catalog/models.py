"""Tables of the race catalog."""

from datetime import date, datetime
from uuid import UUID

from sqlalchemy import CheckConstraint, ForeignKey, Index
from sqlalchemy.orm import Mapped, mapped_column

from skadi.catalog.facts import Facts
from skadi.models import Base, Key


class Race(Base):
    """A race from the calendar, or one that a team added for itself."""

    __tablename__ = "races"
    __table_args__ = (
        CheckConstraint("(source_id is null) <> (team_id is null)", name="origin"),
        Index("ix_races_start_date", "start_date"),
        Index("ix_races_series_key", "series_key"),
    )

    id: Mapped[Key]
    # Id in the calendar.
    source_id: Mapped[UUID | None] = mapped_column(unique=True)
    # Only this team sees the race.
    team_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("teams.id", ondelete="CASCADE"), index=True
    )
    series_key: Mapped[str]
    start_date: Mapped[date]
    # The facts as JSON. Use the property, which checks and converts them.
    document: Mapped[str]
    # The calendar no longer lists it.
    withdrawn: Mapped[bool] = mapped_column(default=False)
    updated_at: Mapped[datetime]

    @property
    def facts(self) -> Facts:
        """Read the facts. A field that was added later gets its default."""
        return Facts.model_validate_json(self.document)

    def describe(self, facts: Facts, now: datetime) -> None:
        """Replace the facts and the columns that queries use."""
        self.document = facts.model_dump_json()
        self.series_key, self.start_date = facts.series_key, facts.start_date
        self.updated_at = now


class RaceChange(Base):
    """One entry of the change feed. Its id comes from the calendar, so it is kept once."""

    __tablename__ = "race_changes"

    id: Mapped[UUID] = mapped_column(primary_key=True)
    race_id: Mapped[UUID] = mapped_column(ForeignKey("races.id", ondelete="CASCADE"), index=True)
    kind: Mapped[str]
    old_value: Mapped[str]
    new_value: Mapped[str]
    detected_at: Mapped[datetime]


class Watermark(Base):
    """How far a feed of the calendar was read."""

    __tablename__ = "watermarks"

    name: Mapped[str] = mapped_column(primary_key=True)
    read_until: Mapped[datetime]
