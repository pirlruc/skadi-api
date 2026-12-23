"""Watch the rows that a request locks, in the order it locks them."""

import re
import threading
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field
from uuid import UUID

from sqlalchemy import Connection, Engine, event

_LOCKING = re.compile(r"\bFOR (NO KEY )?UPDATE\b|^\s*(UPDATE|DELETE FROM|INSERT INTO)\s", re.I)
_TABLE = re.compile(r"\b(?:FROM|UPDATE|INTO)\s+(\w+)", re.I)
TABLES = ("teams", "races", "users", "envelopes", "data_requests")


@dataclass
class Taken:
    """One statement that locks rows of a table."""

    table: str
    athletes: list[UUID]


@dataclass
class Recorder:
    """The locking statements of the current request."""

    taken: list[Taken] = field(default_factory=list)

    def see(self, statement: str, parameters: dict[str, object] | tuple[object, ...]) -> None:
        """Keep a statement that locks rows of a table that matters here."""
        found = _TABLE.search(statement)
        if found is None or found.group(1) not in TABLES or not _LOCKING.search(statement):
            return
        # A write to a row that was locked before takes no new lock on a team or a race.
        if found.group(1) in ("teams", "races") and " FOR " not in statement.upper():
            return
        values = parameters.values() if isinstance(parameters, dict) else parameters
        ids = [value for value in values if isinstance(value, UUID)]
        self.taken.append(Taken(found.group(1), ids))

    def mark(self) -> None:
        """Forget what came before."""
        self.taken.clear()

    def problems(self) -> list[str]:
        """List every place where the order breaks the rule of the vault."""
        found: list[str] = []
        have_user = False
        locked: set[UUID] = set()
        rank = {name: number for number, name in enumerate(TABLES)}
        previous = 0
        for step in self.taken:
            if step.table in ("teams", "races") and rank[step.table] < previous:
                found.append(f"{step.table} after a row of a later table")
            if step.table == "users":
                have_user = True
                for ident in step.athletes:
                    if ident not in locked and locked and ident < max(locked):
                        found.append("an athlete after a larger one")
                    locked.add(ident)
            if step.table in ("envelopes", "data_requests") and not have_user:
                found.append(f"{step.table} before the athlete")
            previous = max(previous, rank[step.table])
        return found


@contextmanager
def watching(engine: Engine) -> Iterator[Recorder]:
    """Record the locking statements that run on this engine."""
    recorder = Recorder()

    def listener(
        _conn: object, _cursor: object, statement: str, parameters: dict[str, object], *_: object
    ) -> None:
        recorder.see(statement, parameters)

    event.listen(engine, "before_cursor_execute", listener)
    try:
        yield recorder
    finally:
        event.remove(engine, "before_cursor_execute", listener)


def _locks(statement: str, table: str) -> bool:
    """Say whether a statement locks rows of a table with SELECT ... FOR UPDATE."""
    plain = " ".join(statement.split())
    return f"FROM {table} " in plain and plain.endswith(("FOR UPDATE", "FOR NO KEY UPDATE"))


@dataclass
class Gates:
    """Events that make a revoke and a worker take their first locks in the unlucky order."""

    athlete_locked: threading.Event = field(default_factory=threading.Event)
    revoke_started: threading.Event = field(default_factory=threading.Event)
    envelope_held: threading.Event = field(default_factory=threading.Event)

    @staticmethod
    def who(conn: Connection, statement: str) -> str:
        """Name the request by its first statement on the connection."""
        plain = " ".join(statement.split())
        if "FROM envelopes WHERE envelopes.id = " in plain:
            conn.info["who"] = "revoke"
        if "envelopes.expires_at <=" in plain:
            conn.info["who"] = "expire"
        return str(conn.info.get("who", ""))

    def before(self, conn: Connection, _cursor: object, statement: str, *_: object) -> None:
        """Hold the revoke before its athlete lock when it holds the envelope already."""
        name = self.who(conn, statement)
        if name == "revoke" and _locks(statement, "users") and self.envelope_held.is_set():
            self.athlete_locked.wait(3)
        if name == "expire" and _locks(statement, "users"):
            self.revoke_started.wait(3)

    def after(self, conn: Connection, _cursor: object, statement: str, *_: object) -> None:
        """Tell the other side what this one has locked."""
        name = self.who(conn, statement)
        if name == "revoke" and (_locks(statement, "users") or _locks(statement, "envelopes")):
            self.revoke_started.set()
            if _locks(statement, "envelopes"):
                self.envelope_held.set()
        if name == "expire" and _locks(statement, "users"):
            self.athlete_locked.set()


def cross(engine: Engine, revoke: Callable[[], None], work: Callable[[], None]) -> list[Exception]:
    """Run a revoke and the worker at once, gated so that the old lock order deadlocks."""
    gates, errors = Gates(), []

    def guarded(step: Callable[[], None]) -> Callable[[], None]:
        def run() -> None:
            try:
                step()
            except Exception as error:
                errors.append(error)

        return run

    event.listen(engine, "before_cursor_execute", gates.before)
    event.listen(engine, "after_cursor_execute", gates.after)
    try:
        threads = [threading.Thread(target=guarded(step)) for step in (revoke, work)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join(30)
        assert not any(thread.is_alive() for thread in threads)
    finally:
        event.remove(engine, "before_cursor_execute", gates.before)
        event.remove(engine, "after_cursor_execute", gates.after)
    return errors
