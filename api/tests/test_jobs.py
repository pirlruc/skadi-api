"""The queue, its retries, and the mail server."""

from dataclasses import replace
from datetime import timedelta

from sqlalchemy import select

from calendar_kit import make_facts
from kit import Town
from people import Json
from skadi.deps import Context
from skadi.jobs.models import Job
from skadi.jobs.queue import claim, enqueue
from skadi.jobs.worker import PERIODS, run_one

BODY: Json = {"email": "ana@example.org", "alias": "Ana", "password": "uma palavra comprida"}


def _mail_job(app: Context) -> Job:
    """Return the only mail job."""
    with app.sessions() as db:
        return db.scalars(select(Job).where(Job.kind == "mail")).one()


def test_a_mail_waits_for_the_server(town: Town) -> None:
    """A failure is tried again later, and the log has no address."""
    town.world.mail_works = False
    town.visitor().call("POST", "/auth/register", BODY, 202)
    town.work()
    job = _mail_job(town.app)
    assert (job.status, job.attempts, job.last_error) == ("queued", 1, "ConnectionError")
    town.world.mail_works = True
    town.work()
    assert not town.world.mails
    town.pass_time(minutes=1)
    town.work()
    assert len(town.world.mails) == 1
    assert _mail_job(town.app).status == "done"


def test_a_job_that_always_fails_is_given_up(town: Town) -> None:
    """Six attempts over about three hours."""
    town.world.mail_works = False
    town.visitor().call("POST", "/auth/register", BODY, 202)
    for _ in range(8):
        town.work()
        town.pass_time(hours=9)
    job = _mail_job(town.app)
    assert (job.status, job.attempts) == ("dead", 6)


def test_a_job_of_a_dead_worker_is_taken_again(town: Town) -> None:
    """The lease ends after ten minutes."""
    with town.app.sessions() as db:
        enqueue(db, town.world.now, "clean", key="once")
        enqueue(db, town.world.now, "clean", key="once")
        db.commit()
        assert claim(db, town.world.now) is not None
        assert claim(db, town.world.now + timedelta(minutes=5)) is None
        assert claim(db, town.world.now + timedelta(minutes=11)) is not None


def test_old_rows_are_deleted(town: Town) -> None:
    """Finished jobs, sessions, and throttles do not pile up."""
    town.person("Ana")
    town.pass_time(days=61)
    town.work()
    with town.app.sessions() as db:
        kinds = db.scalars(select(Job.kind).where(Job.status == "done")).all()
    assert sorted(kinds) == sorted(PERIODS)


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


def test_a_stack_can_turn_off_the_calendar_jobs(town: Town) -> None:
    """A smoke run must send nothing to an external service (APP-TEST-002)."""
    quiet = replace(town.app, settings=town.app.settings.model_copy(update={"catalog_sync": False}))
    town.world.calendar.put(make_facts(), town.world.now)
    while run_one(quiet):
        pass
    with town.app.sessions() as db:
        kinds = set(db.scalars(select(Job.kind)))
    assert kinds == set(PERIODS) - {"catalog", "catalog_review"}
    assert town.world.calendar.asked == []
