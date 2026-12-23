"""Follow a `merged` change of the calendar: two events became one, and one race row survives.

The row that survives keeps its id, so the envelopes sealed for it stay valid unless their race or
distance changes. Those are dropped with the action `merged` and asked again.
"""

from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from skadi.catalog import source
from skadi.catalog.client import SourceMissing
from skadi.catalog.facts import Facts
from skadi.catalog.merge_moves import move_children, take_over
from skadi.catalog.merge_twins import Twins, twins
from skadi.catalog.models import Race, RaceChange
from skadi.deps import Context
from skadi.notices.notify import notify
from skadi.results.models import Result
from skadi.season.models import Enrollment, TeamRace
from skadi.social.models import Vote
from skadi.teams.queries import lock_team, members_with
from skadi.vault.audit import lock_athletes
from skadi.vault.models import Envelope

_TRIES = 3


def _by_source(db: Session, source_id: UUID) -> Race | None:
    """Find the copy of an event of the calendar."""
    found: Race | None = db.scalar(select(Race).where(Race.source_id == source_id))
    return found


def _used(db: Session, race_id: UUID) -> bool:
    """Tell whether a team keeps anything on a race."""
    for column in (TeamRace.race_id, Vote.race_id, Result.race_id, Envelope.race_id):
        if db.scalar(select(func.count()).where(column == race_id)):
            return True
    return False


def lock_rows(db: Session, race_ids: list[UUID]) -> bool:
    """Lock the teams, the races, and the athletes in the order of the vault. Tell if it held."""
    held: set[UUID] = set()
    for _ in range(_TRIES):
        teams = set(db.scalars(select(TeamRace.team_id).where(TeamRace.race_id.in_(race_ids))))
        for team_id in sorted(teams - held):
            lock_team(db, team_id)
        held |= teams
        db.scalars(
            select(Race.id).where(Race.id.in_(race_ids)).order_by(Race.id).with_for_update()
        ).all()
        again = set(db.scalars(select(TeamRace.team_id).where(TeamRace.race_id.in_(race_ids))))
        if again <= held:
            lock_athletes(db, _athletes(db, race_ids))
            return True
    return False


def _athletes(db: Session, race_ids: list[UUID]) -> set[UUID]:
    """Return the athletes who have an enrollment or an envelope on these races."""
    enrolled = (
        select(Enrollment.user_id)
        .join(TeamRace, TeamRace.id == Enrollment.team_race_id)
        .where(TeamRace.race_id.in_(race_ids))
    )
    sealed = select(Envelope.user_id).where(Envelope.race_id.in_(race_ids))
    return set(db.scalars(enrolled)) | set(db.scalars(sealed))


def merge(app: Context, db: Session, change: source.Change) -> bool:
    """Apply one `merged` change in one transaction. Tell whether anything was written."""
    old = _uuid(change.old_value)
    if old is None:
        return False
    gone, kept = _by_source(db, old), _by_source(db, change.event_id)
    if gone is None or gone is kept:
        stored = _note(db, change, kept)
        db.commit()
        return stored
    held = _hold(app, db, gone, kept, change)
    if held is None:
        return False
    gone, facts = held
    ids = [gone.id, *_ids(kept)]
    teams = set(db.scalars(select(TeamRace.team_id).where(TeamRace.race_id.in_(ids))))
    mapping = twins(gone.facts, facts)
    survivor = _combine(app, db, (gone, kept), facts, change, mapping)
    db.flush()
    _note(db, change, survivor)
    for team_id in sorted(teams):
        people = [row.user_id for row in members_with(db, team_id)]
        notify(db, app.now(), people, "race_merged", team_id, survivor.id, str(change.id))
    db.commit()
    return True


def _combine(
    app: Context,
    db: Session,
    races: tuple[Race, Race | None],
    facts: Facts,
    change: source.Change,
    mapping: Twins,
) -> Race:
    """Move the old race into the kept one, or let the old row take the place of an unused one."""
    gone, kept = races
    if kept is None or not _used(db, kept.id):
        return take_over(app, db, gone, kept, facts, change, mapping)
    move_children(app, db, gone, kept, mapping)
    return kept


def _uuid(text: str) -> UUID | None:
    """Read an id, or None when the text is not one."""
    try:
        return UUID(text)
    except ValueError:
        return None


def _ids(race: Race | None) -> list[UUID]:
    """Return the id of a race that exists, as a list."""
    return [] if race is None else [race.id]


def _hold(
    app: Context, db: Session, gone: Race, kept: Race | None, change: source.Change
) -> tuple[Race, Facts] | None:
    """Read the facts of the kept event and lock both races. None means nothing to do now."""
    try:
        facts = kept.facts if kept else source.read_facts(app.fetch, change.event_id)
    except SourceMissing:
        return None
    if not lock_rows(db, [gone.id, *_ids(kept)]):
        db.rollback()
        return None
    locked = db.get(Race, gone.id, populate_existing=True)
    if locked is None:
        db.rollback()
        return None
    return locked, facts


def _note(db: Session, change: source.Change, race: Race | None) -> bool:
    """Keep the entry of the feed once. It belongs to the race that survived."""
    if race is None:
        return False
    row = insert(RaceChange).values(
        id=change.id,
        race_id=race.id,
        kind=change.change_type,
        old_value=change.old_value,
        new_value=change.new_value,
        detected_at=change.detected_at,
    )
    return db.scalar(row.on_conflict_do_nothing().returning(RaceChange.id)) is not None
