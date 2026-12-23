"""Make a revoke and a worker take their first locks in the unlucky order, at the same time."""

import threading
from collections.abc import Callable
from dataclasses import dataclass, field

from sqlalchemy import Connection, Engine, event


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
