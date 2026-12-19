"""Tables of the season."""

from datetime import datetime
from uuid import UUID

from sqlalchemy import CheckConstraint, ForeignKey, UniqueConstraint, Uuid
from sqlalchemy.dialects.postgresql import ARRAY
from sqlalchemy.orm import Mapped, mapped_column

from skadi.models import Base, Key, TeamRef, UserRef


class TeamRace(Base):
    """A race that a team considers or has chosen."""

    __tablename__ = "team_races"
    __table_args__ = (
        UniqueConstraint("team_id", "race_id"),
        CheckConstraint("stage in ('candidate', 'selected', 'dropped')", name="stage"),
        CheckConstraint("subsidy_kind in ('none', 'percent', 'cap')", name="subsidy_kind"),
        CheckConstraint("priority between -2 and 2", name="priority"),
        CheckConstraint("quality between -2 and 2", name="quality"),
    )

    id: Mapped[Key]
    team_id: Mapped[TeamRef]
    # No cascade: a race that a team uses cannot be deleted on its own.
    race_id: Mapped[UUID] = mapped_column(ForeignKey("races.id"), index=True)
    stage: Mapped[str]
    # Last moment to sign up in the team. It also ends the shared personal data.
    deadline: Mapped[datetime | None]
    # Distances the team supports. Empty means all of them.
    distance_ids: Mapped[list[UUID]] = mapped_column(ARRAY(Uuid))
    subsidy_kind: Mapped[str]
    # Percent, or the most the team pays in cents.
    subsidy_value: Mapped[int]
    # Opinion of the admins, from -2 to 2. The score uses both.
    priority: Mapped[int]
    quality: Mapped[int]
    notes: Mapped[str]
    created_at: Mapped[datetime]


class Enrollment(Base):
    """An athlete in a race, and what it costs. Amounts are in cents."""

    __tablename__ = "enrollments"
    __table_args__ = (
        UniqueConstraint("team_race_id", "user_id"),
        CheckConstraint(
            "status in ('interested', 'approved', 'enrolled', 'confirmed', 'cancelled')",
            name="status",
        ),
        CheckConstraint(
            "payment in ('pending', 'paid_by_team', 'reimbursed', 'paid_by_athlete')",
            name="payment",
        ),
    )

    id: Mapped[Key]
    team_race_id: Mapped[UUID] = mapped_column(
        ForeignKey("team_races.id", ondelete="CASCADE"), index=True
    )
    user_id: Mapped[UserRef]
    # Empty while the organizer has not announced the distances.
    distance_id: Mapped[UUID | None]
    distance_name: Mapped[str]
    federated: Mapped[bool]
    status: Mapped[str]
    bib: Mapped[str | None]
    tier_name: Mapped[str]
    quoted_price_cents: Mapped[int | None]
    actual_price_cents: Mapped[int | None]
    team_share_cents: Mapped[int]
    # The admin typed the share, so the rule no longer changes it.
    team_share_fixed: Mapped[bool]
    payment: Mapped[str]
    created_at: Mapped[datetime]
    updated_at: Mapped[datetime]
