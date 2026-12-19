"""Table of background jobs."""

from datetime import datetime

from sqlalchemy import CheckConstraint, Index
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from skadi.models import Base, Key


class Job(Base):
    """One unit of work. The payload holds ids, never personal data or tokens."""

    __tablename__ = "jobs"
    __table_args__ = (
        CheckConstraint("status in ('queued', 'running', 'done', 'dead')", name="status"),
        Index("ix_jobs_due", "status", "run_after"),
    )

    id: Mapped[Key]
    kind: Mapped[str]
    payload: Mapped[dict[str, str]] = mapped_column(JSONB)
    # A second job with the same key is dropped, also after the first one is done.
    dedupe_key: Mapped[str | None] = mapped_column(unique=True)
    status: Mapped[str] = mapped_column(default="queued")
    attempts: Mapped[int] = mapped_column(default=0)
    run_after: Mapped[datetime]
    locked_until: Mapped[datetime | None]
    last_error: Mapped[str | None]
    created_at: Mapped[datetime]
