"""Add jobs, claim them, and record how they ended."""

from datetime import datetime, timedelta

from sqlalchemy import delete, or_, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from skadi.jobs.models import Job

_LEASE = timedelta(minutes=10)
_KEEP = timedelta(days=14)
_MAX_ATTEMPTS = 6


def enqueue(
    db: Session,
    now: datetime,
    kind: str,
    payload: dict[str, str] | None = None,
    key: str | None = None,
) -> None:
    """Add a job in the transaction of the caller. A known key adds nothing."""
    values = insert(Job).values(
        kind=kind, payload=payload or {}, dedupe_key=key, run_after=now, created_at=now
    )
    db.execute(values.on_conflict_do_nothing(index_elements=[Job.dedupe_key]))


def claim(db: Session, now: datetime) -> Job | None:
    """Take the next due job, or one whose worker died. A job that died six times is given up."""
    lost = (Job.status == "running") & (Job.locked_until < now)
    queued = (Job.status == "queued") & (Job.run_after <= now)
    while True:
        job: Job | None = db.scalar(
            select(Job)
            .where(or_(queued, lost))
            .order_by(Job.run_after)
            .limit(1)
            .with_for_update(skip_locked=True)
        )
        if job is None:
            return None
        if job.status == "running" and job.attempts >= _MAX_ATTEMPTS:
            job.status, job.last_error = "dead", "LeaseExpired"
            db.commit()
            continue
        job.status = "running"
        job.attempts += 1
        job.locked_until = now + _LEASE
        db.commit()
        return job


def finish(job: Job) -> None:
    """Mark a job as done."""
    job.status = "done"
    job.last_error = None


def fail(job: Job, now: datetime, error: Exception) -> None:
    """Wait longer after each failure, then give up. Only the type of the error is kept."""
    job.last_error = type(error).__name__
    job.status = "dead" if job.attempts >= _MAX_ATTEMPTS else "queued"
    job.run_after = now + timedelta(seconds=30) * (1 << 2 * (job.attempts - 1))


def prune(db: Session, now: datetime) -> None:
    """Delete finished jobs after two weeks."""
    ended = Job.status.in_(("done", "dead"))
    db.execute(delete(Job).where(ended, Job.created_at < now - _KEEP))
