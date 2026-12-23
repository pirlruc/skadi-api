"""Watch the rows that a request locks, in the order it locks them."""

import re
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field
from uuid import UUID

from sqlalchemy import Engine, event

_LOCKING = re.compile(r"\bFOR (NO KEY )?UPDATE\b|^\s*(UPDATE|DELETE FROM|INSERT INTO)\s", re.I)
_TABLE = re.compile(r"\b(?:FROM|UPDATE|INTO)\s+(\w+)", re.I)
TABLES = ("teams", "races", "users", "envelopes", "data_requests")
RANK = {name: number for number, name in enumerate(TABLES)}


@dataclass
class Taken:
    """One statement that locks rows of a table."""

    table: str
    athletes: list[UUID]


def _table_of(statement: str) -> str:
    """Return the table of a statement that locks rows of a table that matters, else nothing."""
    found = _TABLE.search(statement)
    if found is None or found.group(1) not in TABLES or not _LOCKING.search(statement):
        return ""
    # A write to a row that was locked before takes no new lock on a team or a race.
    if found.group(1) in ("teams", "races") and " FOR " not in statement.upper():
        return ""
    return found.group(1)


def _table_order(taken: list[Taken]) -> list[str]:
    """Teams and races come before every later table."""
    found, previous = [], 0
    for step in taken:
        if step.table in ("teams", "races") and RANK[step.table] < previous:
            found.append(f"{step.table} after a row of a later table")
        previous = max(previous, RANK[step.table])
    return found


def _athlete_order(taken: list[Taken]) -> list[str]:
    """Athletes are locked in ascending order of their ids."""
    found, locked = [], set[UUID]()
    for ident in (ident for step in taken if step.table == "users" for ident in step.athletes):
        if locked and ident not in locked and ident < max(locked):
            found.append("an athlete after a larger one")
        locked.add(ident)
    return found


def _athlete_first(taken: list[Taken]) -> list[str]:
    """Envelopes and requests of an athlete come after the athlete."""
    found, have_user = [], False
    for step in taken:
        have_user = have_user or step.table == "users"
        if step.table in ("envelopes", "data_requests") and not have_user:
            found.append(f"{step.table} before the athlete")
    return found


@dataclass
class Recorder:
    """The locking statements of the current request."""

    taken: list[Taken] = field(default_factory=list)

    def see(self, statement: str, parameters: dict[str, object] | tuple[object, ...]) -> None:
        """Keep a statement that locks rows of a table that matters here."""
        table = _table_of(statement)
        if table:
            values = parameters.values() if isinstance(parameters, dict) else parameters
            self.taken.append(Taken(table, [value for value in values if isinstance(value, UUID)]))

    def mark(self) -> None:
        """Forget what came before."""
        self.taken.clear()

    def problems(self) -> list[str]:
        """List every place where the order breaks the rule of the vault."""
        return [
            *_table_order(self.taken),
            *_athlete_order(self.taken),
            *_athlete_first(self.taken),
        ]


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
