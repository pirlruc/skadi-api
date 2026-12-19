"""Tables of teams."""

from datetime import datetime
from uuid import UUID

from sqlalchemy import CheckConstraint, ForeignKey, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from skadi.models import Base, Email, Key, TeamRef

_ROLE = "role in ('admin', 'athlete')"


class Team(Base):
    """A running team and the place it measures distances from."""

    __tablename__ = "teams"
    __table_args__ = (
        CheckConstraint("home_lat between -90 and 90", name="home_lat"),
        CheckConstraint("home_lon between -180 and 180", name="home_lon"),
    )

    id: Mapped[Key]
    name: Mapped[str]
    home_label: Mapped[str]
    home_lat: Mapped[float]
    home_lon: Mapped[float]
    created_at: Mapped[datetime]


class Membership(Base):
    """A person in a team."""

    __tablename__ = "memberships"
    __table_args__ = (CheckConstraint(_ROLE, name="role"),)

    team_id: Mapped[UUID] = mapped_column(
        ForeignKey("teams.id", ondelete="CASCADE"), primary_key=True
    )
    user_id: Mapped[UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), primary_key=True, index=True
    )
    role: Mapped[str]
    joined_at: Mapped[datetime]


class Invitation(Base):
    """An open invitation by mail. Accepting or revoking it deletes the row."""

    __tablename__ = "invitations"
    __table_args__ = (
        CheckConstraint(_ROLE, name="role"),
        UniqueConstraint("team_id", "email"),
    )

    id: Mapped[Key]
    team_id: Mapped[TeamRef]
    email: Mapped[Email]
    role: Mapped[str]
    expires_at: Mapped[datetime]
