"""Copy what changed in the calendar."""

from datetime import datetime, timedelta
from uuid import UUID

from sqlalchemy import func, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from skadi.catalog import source
from skadi.catalog.client import SourceMissing
from skadi.catalog.merge import merge
from skadi.catalog.models import Race, RaceChange, Watermark
from skadi.deps import Context
from skadi.jobs.alive import beat
from skadi.logging import log
from skadi.notices.news import tell_change

# The calendar can publish a change with a time that is already in the past.
_OVERLAP = timedelta(hours=1)


def refresh(app: Context, db: Session, _payload: dict[str, str]) -> None:
    """Read the races that changed since the last time, then the change feed."""
    started = app.now()
    since = _read_until(db, "races")
    count = 0
    for ident in source.listed_ids(app.fetch, since):
        count += _copy(app, db, ident)
        beat()
    _mark(db, "races", started)
    # The first copy is not news.
    news = _read_changes(app, db, _read_until(db, "changes") or started)
    _mark(db, "changes", started)
    log("catalog refreshed", count=count, kind=str(news))


def review(app: Context, db: Session, _payload: dict[str, str]) -> None:
    """Compare the full list with the copy. It finds what an earlier read missed."""
    _follow_stored_merges(app, db)
    listed = set(source.listed_ids(app.fetch, None))
    if not listed:
        return
    for ident in listed:
        _copy(app, db, ident)
        beat()
    live = (Race.source_id.is_not(None), Race.withdrawn.is_(False))
    stale = (*live, Race.source_id.not_in(listed))
    total = db.scalar(select(func.count()).where(*live)) or 0
    gone = db.scalar(select(func.count()).where(*stale)) or 0
    # A listing that lacks most of the calendar is a fault of the calendar, not a cleanup.
    if gone * 2 > total:
        log("catalog review skipped", count=gone, kind="most of the calendar is missing")
        return
    db.execute(update(Race).where(*stale).values(withdrawn=True, updated_at=app.now()))


def _follow_stored_merges(app: Context, db: Session) -> None:
    """Apply the merges that an older copy stored and did not follow."""
    rows = db.execute(
        select(RaceChange, Race.source_id)
        .join(Race, Race.id == RaceChange.race_id)
        .where(RaceChange.kind == "merged", Race.source_id.is_not(None))
    ).all()
    for row, event_id in rows:
        try:
            old = UUID(row.old_value)
        except ValueError:
            continue
        if db.scalar(select(Race.id).where(Race.source_id == old)) is None:
            continue
        stored = source.Change(
            id=row.id,
            event_id=event_id,
            change_type=row.kind,
            old_value=row.old_value,
            new_value=row.new_value,
            detected_at=row.detected_at,
        )
        merge(app, db, stored)


def _copy(app: Context, db: Session, ident: UUID) -> bool:
    """Copy one race and tell whether anything was written. Each race is kept on its own."""
    try:
        facts = source.read_facts(app.fetch, ident)
    except SourceMissing:
        return False
    race: Race | None = db.scalar(select(Race).where(Race.source_id == ident))
    if race is not None and race.facts == facts and not race.withdrawn:
        return False
    if race is None:
        race = Race(source_id=ident)
        db.add(race)
    race.describe(facts, app.now())
    race.withdrawn = False
    db.commit()
    return True


def _read_until(db: Session, name: str) -> datetime | None:
    """Return the start of the next read."""
    mark = db.get(Watermark, name)
    return mark.read_until - _OVERLAP if mark else None


def _mark(db: Session, name: str, until: datetime) -> None:
    """Remember how far a feed was read."""
    db.merge(Watermark(name=name, read_until=until))


def _read_changes(app: Context, db: Session, since: datetime) -> int:
    """Keep the news about known races and return how many were new."""
    return sum(_keep(app, db, change) for change in source.changes(app.fetch, since))


def _keep(app: Context, db: Session, change: source.Change) -> bool:
    """Keep one entry of the feed unless it is known, and tell the athletes."""
    if change.change_type == "merged":
        return merge(app, db, change)
    race_id = db.scalar(select(Race.id).where(Race.source_id == change.event_id))
    if race_id is None:
        return False
    row = insert(RaceChange).values(
        id=change.id,
        race_id=race_id,
        kind=change.change_type,
        old_value=change.old_value,
        new_value=change.new_value,
        detected_at=change.detected_at,
    )
    added = db.scalar(row.on_conflict_do_nothing().returning(RaceChange.id))
    if added is None:
        return False
    tell_change(app, db, race_id, change.change_type, change.id)
    return True
