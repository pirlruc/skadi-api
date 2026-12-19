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


def test_a_worker_is_alive_only_after_it_reached_the_queue(
    town: Town, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A round that fails gives no sign of life."""
    stop = threading.Event()

    def fail(_app: Context) -> bool:
        """Lose the database."""
        stop.set()
        raise ConnectionError("down")

    def work(_app: Context) -> bool:
        """Find nothing to do."""
        stop.set()
        return False

    monkeypatch.setattr(worker, "run_one", fail)
    worker.loop(town.app, stop)
    assert not alive.is_alive(time.time())
    stop.clear()
    monkeypatch.setattr(worker, "run_one", work)
    worker.loop(town.app, stop)
    assert alive.is_alive(time.time())
    assert not alive.is_alive(time.time() + alive.MAX_AGE_SECONDS + 1)


def test_the_check_ends_with_a_status(monkeypatch: pytest.MonkeyPatch) -> None:
    """Compose reads the exit status."""
    monkeypatch.delitem(sys.modules, "skadi.jobs.alive")
    for expected in (1, 0):
        with pytest.raises(SystemExit) as ended:
            runpy.run_module("skadi.jobs.alive", run_name="__main__")
        assert ended.value.code == expected
        alive.beat()
