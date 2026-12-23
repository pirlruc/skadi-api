"""Follow a `merged` change of the calendar: two events became one, and one race row survives.

The row that survives keeps its id, so the envelopes sealed for it stay valid unless their race or
distance changes. Those are dropped with the action `merged` and asked again.
"""

from datetime import datetime
from uuid import UUID

from sqlalchemy import delete, func, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from skadi.catalog import source
from skadi.catalog.client import SourceMissing
from skadi.catalog.distances import Distance
from skadi.catalog.facts import Facts
from skadi.catalog.models import Race, RaceChange
from skadi.catalog.names import fold
from skadi.deps import Context
from skadi.notices.models import Notice
from skadi.notices.notify import notify
from skadi.results.models import Result
from skadi.season.models import Enrollment, TeamRace
from skadi.social.models import Trip, Vote
from skadi.teams.queries import lock_team, members_with
from skadi.vault.audit import lock_athletes
from skadi.vault.drops import close, drop, lock_envelopes
from skadi.vault.models import Envelope
from skadi.vault.sharing import reask

_STAGE = {"dropped": 0, "candidate": 1, "selected": 2}
_STATUS = {"cancelled": 0, "interested": 1, "approved": 2, "enrolled": 3, "confirmed": 4}
_TRIES = 3
_NEAR_KM = 0.5
_NEAR_RATIO = 0.05

type Twins = dict[UUID, UUID | None]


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


def _twin(item: Distance, new: Facts, names: dict[str, UUID]) -> UUID | None:
    """Find the distance of the new facts that stands for one of the old facts."""
    match = names.get(fold(item.name))
    if match is not None:
        return match
    wide = max(_NEAR_KM, _NEAR_RATIO * item.distance_km)
    near = [
        other
        for other in new.distances
        if other.sub_discipline == item.sub_discipline
        and abs(other.distance_km - item.distance_km) <= wide
    ]
    nearest = min(near, key=lambda other: abs(other.distance_km - item.distance_km), default=None)
    return nearest.id if nearest else None


def twins(old: Facts, new: Facts) -> Twins:
    """Map the distances that only the old facts have to a twin in the new facts, or to nothing."""
    known = {item.id for item in new.distances}
    names = {fold(item.name): item.id for item in reversed(new.distances)}
    return {item.id: _twin(item, new, names) for item in old.distances if item.id not in known}


def _lock(db: Session, race_ids: list[UUID]) -> bool:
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
    teams = set(
        db.scalars(select(TeamRace.team_id).where(TeamRace.race_id.in_([gone.id, *_ids(kept)])))
    )
    mapping = twins(gone.facts, facts)
    if kept is None or not _used(db, kept.id):
        survivor = _take_over(app, db, gone, kept, facts, change, mapping)
    else:
        _move_children(app, db, gone, kept, mapping)
        survivor = kept
    db.flush()
    _note(db, change, survivor)
    for team_id in sorted(teams):
        people = [row.user_id for row in members_with(db, team_id)]
        notify(db, app.now(), people, "race_merged", team_id, survivor.id, str(change.id))
    db.commit()
    return True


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
    if not _lock(db, [gone.id, *_ids(kept)]):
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


def _take_over(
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
        entry.distance_ids = _mapped(entry.distance_ids, mapping)
    return gone


def _mapped(ids: list[UUID], mapping: Twins) -> list[UUID]:
    """Replace distances by their twins, without repeats."""
    found = {mapping.get(ident, ident) for ident in ids}
    return sorted(ident for ident in found if ident is not None)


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


def _move_children(app: Context, db: Session, gone: Race, kept: Race, mapping: Twins) -> None:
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
            entry.distance_ids = _mapped(entry.distance_ids, mapping)
            moved.append(entry.id)
            continue
        _join_entries(app, db, entry, target, mapping)
        moved.append(target.id)
    db.flush()
    _remap(app, db, moved, mapping, facts)
    _move_votes(db, gone.id, kept.id)
    _move_results(db, gone.id, kept.id)
    for row in lock_envelopes(
        db, db.scalars(select(Envelope.id).where(Envelope.race_id == gone.id))
    ):
        _ask_again(app, db, row)
    for table in (Notice, RaceChange):
        db.execute(update(table).where(table.race_id == gone.id).values(race_id=kept.id))
    db.flush()
    db.delete(gone)


def _join_entries(
    app: Context, db: Session, old: TeamRace, target: TeamRace, mapping: Twins
) -> None:
    """Combine the two entries of a team for the same race. The higher stage decides."""
    if (_STAGE[old.stage], -old.created_at.timestamp()) > (
        _STAGE[target.stage],
        -target.created_at.timestamp(),
    ):
        target.stage, target.deadline = old.stage, old.deadline
        target.subsidy_kind, target.subsidy_value = old.subsidy_kind, old.subsidy_value
        target.priority, target.quality = old.priority, old.quality
    if old.notes and old.notes != target.notes:
        target.notes = f"{target.notes}\n{old.notes}".strip()
    both = old.distance_ids and target.distance_ids
    target.distance_ids = (
        sorted({*_mapped(old.distance_ids, mapping), *target.distance_ids}) if both else []
    )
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
    db.flush()
    db.execute(update(Trip).where(Trip.team_race_id == old.id).values(team_race_id=target.id))
    db.expire_all()
    db.execute(delete(TeamRace).where(TeamRace.id == old.id))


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


def _move_votes(db: Session, old_race: UUID, new_race: UUID) -> None:
    """Keep the higher vote of a member who voted on both."""
    for vote in db.scalars(select(Vote).where(Vote.race_id == old_race)).all():
        other = db.get(Vote, (vote.team_id, new_race, vote.user_id))
        if other is None:
            db.execute(
                update(Vote)
                .where(
                    Vote.race_id == old_race,
                    Vote.team_id == vote.team_id,
                    Vote.user_id == vote.user_id,
                )
                .values(race_id=new_race)
            )
        else:
            other.value = max(other.value, vote.value)
            db.delete(vote)
    db.flush()
    db.expire_all()


def _move_results(db: Session, old_race: UUID, new_race: UUID) -> None:
    """Keep the result of the race that survives when an athlete has one on both."""
    kept = {
        (row.team_id, row.user_id)
        for row in db.scalars(select(Result).where(Result.race_id == new_race))
    }
    for result in db.scalars(select(Result).where(Result.race_id == old_race)).all():
        if (result.team_id, result.user_id) in kept:
            db.delete(result)
        else:
            result.race_id = new_race
    db.flush()
