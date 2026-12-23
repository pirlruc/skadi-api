"""The slots that bound the memory of password hashing in this process."""

import os
from pathlib import Path
from queue import Empty, Queue

from skadi.config import Settings
from skadi.errors import ApiError

MEMORY_KIB = 65536
_PER_HASH = MEMORY_KIB * 1024
_MOST = 16
_CGROUP_MEMORY = Path("/sys/fs/cgroup/memory.max")


def default_slots(memory_max: int | None, cpus: int) -> int:
    """Return how many hashes run at once: a quarter of the memory, at most one per processor."""
    by_memory = memory_max // 4 // _PER_HASH if memory_max else cpus
    return max(1, min(by_memory, cpus, _MOST))


def _memory_limit() -> int | None:
    """Read the memory limit of the container, if it has one."""
    try:
        return int(_CGROUP_MEMORY.read_text(encoding="utf-8").strip())
    except (OSError, ValueError):
        return None


class Pool:
    """The slots that bound the memory of hashing in this process."""

    def __init__(self) -> None:
        """Start with the slots that the machine allows."""
        self.wait = 2.0
        self._free: Queue[None] = Queue()
        self.reset(default_slots(_memory_limit(), os.cpu_count() or 1), self.wait)

    def reset(self, count: int, wait: float) -> None:
        """Replace the slots, for a new configuration."""
        self.wait, self._free = wait, Queue(maxsize=count)
        for _ in range(count):
            self._free.put_nowait(None)

    def configure(self, settings: Settings) -> None:
        """Take the count and the wait from the settings."""
        count = settings.password_hash_slots or default_slots(_memory_limit(), os.cpu_count() or 1)
        self.reset(count, settings.password_hash_wait_seconds)

    def hold(self) -> None:
        """Take a slot, or refuse with 503 when none is free in time."""
        try:
            self._free.get(timeout=self.wait)
        except Empty:
            raise ApiError(
                503, "busy", "O serviço está ocupado. Tenta daqui a pouco.", retry_after=5
            ) from None

    def release(self) -> None:
        """Give a slot back."""
        self._free.put_nowait(None)


POOL = Pool()
