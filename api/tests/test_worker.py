"""The worker process."""

import threading

import pytest
from sqlalchemy import select, update

from skadi.deps import Context
from skadi.jobs import worker
from skadi.jobs.models import Job
from skadi.jobs.queue import enqueue
from tests.kit import Town


def test_the_loop_survives_and_stops(town: Town, monkeypatch: pytest.MonkeyPatch) -> None:
    """An unreachable database does not end the process."""
    stop = threading.Event()
    calls: list[str] = []

    def run(_app: Context) -> bool:
        """Work, fail, then ask the loop to stop."""
        calls.append("run")
        if len(calls) == 2:
            stop.set()
            raise ConnectionError("down")
        return True

    monkeypatch.setattr(worker, "run_one", run)
    worker.loop(town.app, stop)
    assert len(calls) == 2


def test_the_process_starts_from_the_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    """`main` validates the settings and enters the loop."""
    monkeypatch.setenv("SESSION_SECRET", "s" * 32)
    monkeypatch.setenv("AUDIT_SECRET", "a" * 32)
    monkeypatch.setenv("PUBLIC_URL", "https://example.org")
    started: list[bool] = []
    monkeypatch.setattr(worker, "loop", lambda _app, stop: started.append(stop.is_set()))
    worker.main()
    assert started == [False]


def test_an_unknown_job_kind_fails(town: Town) -> None:
    """It is kept as an error and does not stop the worker."""
    with town.app.sessions() as db:
        enqueue(db, town.world.now, "mail", {"about": "verify", "id": "x"})
        db.execute(update(Job).values(kind="unknown"))
        db.commit()
    town.work()
    with town.app.sessions() as db:
        assert db.scalars(select(Job.last_error).where(Job.kind == "unknown")).one() == "KeyError"
