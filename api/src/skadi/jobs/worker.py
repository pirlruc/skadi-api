"""The worker process. It plans periodic jobs and runs due ones."""

import signal
import threading
from collections.abc import Callable, Mapping
from datetime import timedelta

from sqlalchemy.orm import Session

from skadi import mailing
from skadi.auth import sessions, throttle
from skadi.catalog import sync
from skadi.config import load_settings, validate_settings
from skadi.deps import Context, make_context
from skadi.jobs.alive import beat
from skadi.jobs.models import Job
from skadi.jobs.queue import claim, enqueue, fail, finish, prune
from skadi.logging import configure_logging, log
from skadi.notices import news
from skadi.notices.notify import deliver_push
from skadi.vault import expiry

type Handler = Callable[[Context, Session, dict[str, str]], None]

_IDLE_SECONDS = 2.0


def _clean(app: Context, db: Session, _payload: dict[str, str]) -> None:
    """Delete rows that no longer matter."""
    throttle.prune(db, app.now())
    sessions.prune(db, app.now())
    prune(db, app.now())


HANDLERS: Mapping[str, Handler] = {
    "mail": mailing.deliver,
    "clean": _clean,
    "catalog": sync.refresh,
    "catalog_review": sync.review,
    "expire": expiry.expire,
    "remind": news.remind,
    "push": deliver_push,
}
PERIODS: Mapping[str, timedelta] = {
    "clean": timedelta(hours=1),
    "expire": timedelta(minutes=1),
    "remind": timedelta(hours=1),
    "catalog": timedelta(minutes=15),
    "catalog_review": timedelta(days=1),
}

# Jobs that send a request to the scraper.
_EXTERNAL = frozenset({"catalog", "catalog_review"})


def plan(app: Context, db: Session) -> None:
    """Queue each periodic job once per period, however many workers run."""
    now = app.now()
    for kind, period in PERIODS.items():
        if kind in _EXTERNAL and not app.settings.catalog_sync:
            continue
        number = int(now.timestamp() // period.total_seconds())
        enqueue(db, now, kind, key=f"{kind}:{number}")
    db.commit()


def run_one(app: Context) -> bool:
    """Run one due job and return whether there was one."""
    with app.sessions() as db:
        plan(app, db)
        job = claim(db, app.now())
        # Before the job, because a first copy of the calendar takes minutes.
        beat()
        if job is None:
            return False
        _run(app, db, job)
        return True


def _run(app: Context, db: Session, job: Job) -> None:
    """Run a claimed job. Its writes and its result are one transaction."""
    try:
        HANDLERS[job.kind](app, db, job.payload)
    except Exception as error:
        db.rollback()
        fail(job, app.now(), error)
        log("job failed", kind=job.kind, job_id=str(job.id), error=type(error).__name__)
    else:
        finish(job)
        log("job done", kind=job.kind, job_id=str(job.id))
    db.commit()


def loop(app: Context, stop: threading.Event) -> None:
    """Run jobs until the process is asked to stop."""
    while not stop.is_set():
        try:
            busy = run_one(app)
        except Exception as error:
            log("worker cannot reach the queue", error=type(error).__name__)
            busy = False
        if not busy:
            stop.wait(_IDLE_SECONDS)


def main() -> None:
    """Start the worker."""
    settings = load_settings()
    validate_settings(settings)
    configure_logging()
    stop = threading.Event()
    for name in (signal.SIGTERM, signal.SIGINT):
        signal.signal(name, lambda _signal, _frame: stop.set())
    loop(make_context(settings), stop)


if __name__ == "__main__":
    main()
