"""What two entries of one team for the same race become when the races merge."""

from datetime import datetime
from uuid import UUID

from sqlalchemy import delete, select, update
from sqlalchemy.orm import Session

from skadi.catalog.merge_twins import Twins
from skadi.deps import Context
from skadi.season.models import Enrollment, TeamRace
from skadi.social.models import Trip
from skadi.vault.drops import close

_STAGE = {"dropped": 0, "candidate": 1, "selected": 2}
_STATUS = {"cancelled": 0, "interested": 1, "approved": 2, "enrolled": 3, "confirmed": 4}


def mapped(ids: list[UUID], mapping: Twins) -> list[UUID]:
    """Replace distances by their twins, without repeats."""
    found = {mapping.get(ident, ident) for ident in ids}
    return sorted(ident for ident in found if ident is not None)


def join_entries(
    app: Context, db: Session, old: TeamRace, target: TeamRace, mapping: Twins
) -> None:
    """Combine the two entries of a team for the same race. The higher stage decides."""
    _settle_terms(old, target)
    both = old.distance_ids and target.distance_ids
    target.distance_ids = (
        sorted({*mapped(old.distance_ids, mapping), *target.distance_ids}) if both else []
    )
    _join_enrollments(app, db, old, target)
    db.flush()
    db.execute(update(Trip).where(Trip.team_race_id == old.id).values(team_race_id=target.id))
    db.expire_all()
    db.execute(delete(TeamRace).where(TeamRace.id == old.id))


def _rank(entry: TeamRace) -> tuple[int, float]:
    """Order entries: the higher stage, then the older one."""
    return _STAGE[entry.stage], -entry.created_at.timestamp()


def _settle_terms(old: TeamRace, target: TeamRace) -> None:
    """Let the entry of the higher stage decide the terms, and keep both notes."""
    if _rank(old) > _rank(target):
        target.stage, target.deadline = old.stage, old.deadline
        target.subsidy_kind, target.subsidy_value = old.subsidy_kind, old.subsidy_value
        target.priority, target.quality = old.priority, old.quality
    if old.notes and old.notes != target.notes:
        target.notes = f"{target.notes}\n{old.notes}".strip()


def _join_enrollments(app: Context, db: Session, old: TeamRace, target: TeamRace) -> None:
    """Move the enrollments of the old entry. An athlete who has two keeps the better one."""
    theirs = {row.user_id: row for row in _enrollments(db, target.id)}
    for row in _enrollments(db, old.id):
        other = theirs.get(row.user_id)
        if other is not None:
            loser = _loser(row, other)
            close(app, db, loser.id, "merged", None)
            db.delete(loser)
            db.flush()
            if loser is row:
                continue
        row.team_race_id = target.id


def _enrollments(db: Session, entry_id: UUID) -> list[Enrollment]:
    """List the enrollments of an entry, by athlete."""
    rows = db.scalars(
        select(Enrollment).where(Enrollment.team_race_id == entry_id).order_by(Enrollment.user_id)
    )
    return list(rows)


def _loser(first: Enrollment, second: Enrollment) -> Enrollment:
    """Pick the enrollment to close: the lower status, then the older one."""

    def rank(row: Enrollment) -> tuple[int, datetime]:
        return _STATUS[row.status], row.updated_at

    return second if rank(first) > rank(second) else first
