"""The queue, its retries, and the mail server."""

from sqlalchemy import select

from kit import Town
from skadi.jobs.models import Job
from skadi.jobs.worker import PERIODS


def test_old_rows_are_deleted(town: Town) -> None:
    """Finished jobs, sessions, and throttles do not pile up."""
    town.person("Ana")
    town.pass_time(days=61)
    town.work()
    with town.app.sessions() as db:
        kinds = db.scalars(select(Job.kind).where(Job.status == "done")).all()
    assert sorted(kinds) == sorted(PERIODS)
