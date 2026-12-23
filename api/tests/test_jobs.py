"""The queue, its retries, and the mail server."""

from sqlalchemy import select

from kit import Town
from people import Json
from skadi.deps import Context
from skadi.jobs.models import Job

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
