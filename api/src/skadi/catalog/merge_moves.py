"""Move the data of the old race to the race that survives, and ask for sealed data again."""

from uuid import UUID

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from skadi.catalog import source
from skadi.catalog.facts import Facts
from skadi.catalog.merge_entries import join_entries, mapped
from skadi.catalog.merge_rows import move_results, move_votes
from skadi.catalog.merge_twins import Twins
from skadi.catalog.models import Race, RaceChange
from skadi.deps import Context
from skadi.notices.models import Notice
from skadi.season.models import Enrollment, TeamRace
from skadi.vault.drops import drop, lock_envelopes
from skadi.vault.models import Envelope
from skadi.vault.sharing import reask


def take_over(
    app: Context,
    db: Session,
    gone: Race,
    kept: Race | None,
    facts: Facts,
    change: source.Change,
    mapping: Twins,
) -> Race:
    """The old row survives under the id of the kept event, and takes its facts."""
    if kept is not None:
        for table in (Notice, RaceChange):
            db.execute(update(table).where(table.race_id == kept.id).values(race_id=gone.id))
        db.delete(kept)
        db.flush()
    gone.source_id = change.event_id
    gone.describe(facts, app.now())
    gone.withdrawn = False
    entries = db.scalars(select(TeamRace).where(TeamRace.race_id == gone.id)).all()
    _remap(app, db, [entry.id for entry in entries], mapping, facts)
    for row in lock_envelopes(
        db,
        db.scalars(
            select(Envelope.id).where(
                Envelope.race_id == gone.id, Envelope.distance_id.in_(list(mapping))
            )
        ),
    ):
        _ask_again(app, db, row)
    for entry in entries:
        entry.distance_ids = mapped(entry.distance_ids, mapping)
    return gone


def _remap(app: Context, db: Session, entry_ids: list[UUID], mapping: Twins, facts: Facts) -> None:
    """Point enrollments at the twin of their distance."""
    if not mapping:
        return
    rows = db.scalars(
        select(Enrollment).where(
            Enrollment.team_race_id.in_(entry_ids), Enrollment.distance_id.in_(list(mapping))
        )
    )
    for row in rows:
        twin = mapping[row.distance_id] if row.distance_id else None
        found = facts.distance(twin) if twin else None
        row.distance_id = twin
        row.distance_name = found.name if found else row.distance_name
        row.updated_at = app.now()


def _ask_again(app: Context, db: Session, row: Envelope) -> None:
    """Drop an envelope that no longer fits its race or distance, and ask for it again."""
    drop(app, db, [row], "merged", None)
    reask(db, row, app.now())


def move_children(app: Context, db: Session, gone: Race, kept: Race, mapping: Twins) -> None:
    """Move what teams keep on the old race to the kept race, and delete the old race."""
    facts = kept.facts
    survivors = {
        entry.team_id: entry
        for entry in db.scalars(select(TeamRace).where(TeamRace.race_id == kept.id))
    }
    moved: list[UUID] = []
    for entry in db.scalars(select(TeamRace).where(TeamRace.race_id == gone.id)).all():
        target = survivors.get(entry.team_id)
        if target is None:
            entry.race_id = kept.id
            entry.distance_ids = mapped(entry.distance_ids, mapping)
            moved.append(entry.id)
            continue
        join_entries(app, db, entry, target, mapping)
        moved.append(target.id)
    db.flush()
    _remap(app, db, moved, mapping, facts)
    move_votes(db, gone.id, kept.id)
    move_results(db, gone.id, kept.id)
    for row in lock_envelopes(
        db, db.scalars(select(Envelope.id).where(Envelope.race_id == gone.id))
    ):
        _ask_again(app, db, row)
    for table in (Notice, RaceChange):
        db.execute(update(table).where(table.race_id == gone.id).values(race_id=kept.id))
    db.flush()
    db.delete(gone)
