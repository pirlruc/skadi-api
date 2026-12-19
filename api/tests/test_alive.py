"""The health check of the worker."""

import runpy
import sys
import tempfile
import threading
import time
from pathlib import Path

import pytest

from skadi.deps import Context
from skadi.jobs import alive, worker
from tests.kit import Town


@pytest.fixture(autouse=True)
def _own_folder(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Keep the file away from other workers on this machine."""
    monkeypatch.setattr(tempfile, "tempdir", str(tmp_path))


def test_a_worker_that_cannot_reach_the_queue_is_not_alive(
    town: Town, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A round that fails gives no sign of life."""
    stop = threading.Event()

    def fail(*_args: object) -> None:
        """Lose the database."""
        stop.set()
        raise ConnectionError("down")

    monkeypatch.setattr(worker, "claim", fail)
    worker.loop(town.app, stop)
    assert not alive.is_alive(time.time())


def test_a_worker_is_alive_during_a_long_job(town: Town, monkeypatch: pytest.MonkeyPatch) -> None:
    """The first job can take minutes, so the sign of life does not wait for its end."""
    seen: list[bool] = []

    def work(*_args: object) -> None:
        """Look at the health check from inside a job."""
        seen.append(alive.is_alive(time.time()))

    monkeypatch.setattr(worker, "HANDLERS", dict.fromkeys(worker.HANDLERS, work))
    while worker.run_one(town.app):
        pass
    assert seen
    assert all(seen)
    assert not alive.is_alive(time.time() + alive.MAX_AGE_SECONDS + 1)


def test_the_check_ends_with_a_status(monkeypatch: pytest.MonkeyPatch) -> None:
    """Compose reads the exit status."""
    monkeypatch.delitem(sys.modules, "skadi.jobs.alive")
    for expected in (1, 0):
        with pytest.raises(SystemExit) as ended:
            runpy.run_module("skadi.jobs.alive", run_name="__main__")
        assert ended.value.code == expected
        alive.beat()
