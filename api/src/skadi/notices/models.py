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


class NoticeSettings(Base):
    """How a person wants to hear from the app. Without a row every channel is on."""

    __tablename__ = "notice_settings"

    user_id: Mapped[UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    mail: Mapped[bool]


class PushAddress(Base):
    """A browser that wants to be woken."""

    __tablename__ = "push_addresses"

    id: Mapped[Key]
    user_id: Mapped[UserRef]
    address: Mapped[str] = mapped_column(unique=True)


class CalendarFeed(Base):
    """The calendar address of a person. A new row is a new address."""

    __tablename__ = "calendar_feeds"

    id: Mapped[Key]
    user_id: Mapped[UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), unique=True)
