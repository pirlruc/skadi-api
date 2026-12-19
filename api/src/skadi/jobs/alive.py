"""The sign of life of the worker. `python -m skadi.jobs.alive` is its health check."""

import tempfile
import time
from pathlib import Path

# A copy of the whole calendar can take a few minutes.
MAX_AGE_SECONDS = 600
_FILE = "skadi-worker-alive"


def _path() -> Path:
    """Return the file that the worker touches."""
    return Path(tempfile.gettempdir()) / _FILE


def beat() -> None:
    """Say that the worker reached the queue."""
    _path().touch()


def is_alive(now: float) -> bool:
    """Tell whether the worker reached the queue a short time ago."""
    path = _path()
    return path.exists() and now - path.stat().st_mtime < MAX_AGE_SECONDS


if __name__ == "__main__":
    raise SystemExit(0 if is_alive(time.time()) else 1)
