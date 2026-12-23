"""A job that cannot finish is given up, and a stack can turn the scheduler off."""

from datetime import timedelta

from sqlalchemy import select

from kit import Town
from skadi.jobs.models import Job
from skadi.jobs.queue import claim, enqueue


def test_a_job_of_a_dead_worker_is_taken_again(town: Town) -> None:
    """The lease ends after ten minutes."""
    with town.app.sessions() as db:
        enqueue(db, town.world.now, "clean", key="once")
        enqueue(db, town.world.now, "clean", key="once")
        db.commit()
        assert claim(db, town.world.now) is not None
        assert claim(db, town.world.now + timedelta(minutes=5)) is None
        assert claim(db, town.world.now + timedelta(minutes=11)) is not None


def test_a_job_that_kills_its_worker_is_given_up(town: Town) -> None:
    """Only a crash counts here: the lease runs out six times, and the seventh claim marks it dead."""
    with town.app.sessions() as db:
        enqueue(db, town.world.now, "clean")
        db.commit()
        for turn in range(6):
            assert claim(db, town.world.now + timedelta(minutes=11 * turn)) is not None
        assert claim(db, town.world.now + timedelta(minutes=11 * 6)) is None
        job = db.scalars(select(Job)).one()
        assert (job.status, job.attempts, job.last_error) == ("dead", 6, "LeaseExpired")
