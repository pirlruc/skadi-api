"""Table of notices."""

from datetime import datetime
from uuid import UUID

from sqlalchemy import ForeignKey
from sqlalchemy.orm import Mapped, mapped_column

from skadi.models import Base, Key, TeamRef, UserRef


class Notice(Base):
    """One message to one person about a race of a team."""

    __tablename__ = "notices"

    id: Mapped[Key]
    user_id: Mapped[UserRef]
    team_id: Mapped[TeamRef]
    race_id: Mapped[UUID] = mapped_column(ForeignKey("races.id", ondelete="CASCADE"), index=True)
    kind: Mapped[str]
    # A second notice with the same key is dropped.
    dedupe_key: Mapped[str] = mapped_column(unique=True)
    created_at: Mapped[datetime]
    read_at: Mapped[datetime | None]
