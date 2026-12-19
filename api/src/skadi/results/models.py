"""Tables of results."""

from datetime import datetime
from uuid import UUID

from sqlalchemy import CheckConstraint, ForeignKey, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from skadi.models import Base, Key, TeamRef, UserRef


class ResultName(Base):
    """A name that an athlete chose to show in result lists, so an admin can match it."""

    __tablename__ = "result_names"

    user_id: Mapped[UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    name: Mapped[str] = mapped_column(primary_key=True)


class Result(Base):
    """How one athlete did in one race. Length and climb are kept as they were then."""

    __tablename__ = "results"
    __table_args__ = (
        UniqueConstraint("team_id", "race_id", "user_id"),
        CheckConstraint("outcome in ('finished', 'dnf', 'dns')", name="outcome"),
        CheckConstraint("(outcome = 'finished') = (seconds is not null)", name="seconds"),
    )

    id: Mapped[Key]
    team_id: Mapped[TeamRef]
    user_id: Mapped[UserRef]
    race_id: Mapped[UUID] = mapped_column(ForeignKey("races.id"), index=True)
    distance_name: Mapped[str]
    distance_km: Mapped[float]
    elevation_gain_m: Mapped[int | None]
    outcome: Mapped[str]
    seconds: Mapped[int | None]
    overall_rank: Mapped[int | None]
    gender_rank: Mapped[int | None]
    category_rank: Mapped[int | None]
    category: Mapped[str]
    finishers: Mapped[int | None]
    # False while the athlete or an admin has to check a match.
    confirmed: Mapped[bool]
    created_at: Mapped[datetime]
