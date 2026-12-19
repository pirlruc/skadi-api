"""Tables of votes, ratings, and trips."""

from datetime import datetime
from uuid import UUID

from sqlalchemy import CheckConstraint, ForeignKey, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from skadi.models import Base, Key, TeamRef, UserRef


class Vote(Base):
    """Whether a member would go to a race: 0 no, 1 maybe, 2 yes."""

    __tablename__ = "votes"
    __table_args__ = (CheckConstraint("value between 0 and 2", name="value"),)

    team_id: Mapped[UUID] = mapped_column(
        ForeignKey("teams.id", ondelete="CASCADE"), primary_key=True
    )
    race_id: Mapped[UUID] = mapped_column(
        ForeignKey("races.id", ondelete="CASCADE"), primary_key=True, index=True
    )
    user_id: Mapped[UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), primary_key=True, index=True
    )
    value: Mapped[int]


class Rating(Base):
    """The opinion of a member about one edition. Every mark goes from 1 to 5."""

    __tablename__ = "ratings"
    __table_args__ = (
        UniqueConstraint("team_id", "user_id", "series_key", "year"),
        CheckConstraint("overall between 1 and 5", name="overall"),
    )

    id: Mapped[Key]
    team_id: Mapped[TeamRef]
    user_id: Mapped[UserRef]
    # A rating is about the series, so it survives the race and helps the next edition.
    series_key: Mapped[str]
    year: Mapped[int]
    organizer: Mapped[str | None]
    overall: Mapped[int]
    course: Mapped[int | None]
    aid_stations: Mapped[int | None]
    organization: Mapped[int | None]
    value_for_money: Mapped[int | None]
    tips: Mapped[str]
    updated_at: Mapped[datetime]


class Trip(Base):
    """A car or a place to sleep with room for teammates."""

    __tablename__ = "trips"
    __table_args__ = (
        CheckConstraint("kind in ('car', 'lodging')", name="kind"),
        CheckConstraint("places between 1 and 50", name="places"),
    )

    id: Mapped[Key]
    team_race_id: Mapped[UUID] = mapped_column(
        ForeignKey("team_races.id", ondelete="CASCADE"), index=True
    )
    user_id: Mapped[UserRef]
    kind: Mapped[str]
    place: Mapped[str]
    starts_at: Mapped[datetime | None]
    places: Mapped[int]
    notes: Mapped[str]


class TripPlace(Base):
    """A place taken by a teammate."""

    __tablename__ = "trip_places"

    trip_id: Mapped[UUID] = mapped_column(
        ForeignKey("trips.id", ondelete="CASCADE"), primary_key=True
    )
    user_id: Mapped[UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), primary_key=True, index=True
    )
