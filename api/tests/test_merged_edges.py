"""Changes that cannot be applied now, and what a merge leaves behind when it gives up."""

from collections.abc import Callable
from uuid import UUID, uuid4

import pytest
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from calendar_kit import make_facts
from merge_kit import id_of, races, source_of
from scene import Scene
from skadi.catalog import merge as merging
from skadi.catalog.models import Race
from skadi.catalog.source import Change


def _change(scene: Scene, old: str, event: UUID) -> Change:
    """Build a `merged` change of the feed."""
    return Change(
        id=uuid4(),
        event_id=event,
        change_type="merged",
        old_value=old,
        new_value="",
        detected_at=scene.town.world.now,
    )


def _apply(scene: Scene, change: Change) -> bool:
    """Apply a change in a session of its own."""
    with scene.town.app.sessions() as db:
        return merging.merge(scene.town.app, db, change)


def test_a_change_that_names_no_known_race_is_ignored(scene: Scene) -> None:
    """An old value that is no id, and two events that no copy knows, write nothing."""
    assert not _apply(scene, _change(scene, "not an id", uuid4()))
    assert not _apply(scene, _change(scene, str(uuid4()), uuid4()))
    assert len(races(scene.town)) == 1


def test_a_merge_waits_when_the_kept_event_is_not_in_the_calendar(scene: Scene) -> None:
    """The old race stays as it is until the kept event can be read."""
    old = source_of(scene.town, id_of(scene.race))
    assert not _apply(scene, _change(scene, str(old), uuid4()))
    assert [race.id for race in races(scene.town)] == [id_of(scene.race)]


def _patched(
    scene: Scene, monkeypatch: pytest.MonkeyPatch, lock: Callable[[Session, list[UUID]], bool]
) -> bool:
    """Apply a merge into a new event while the lock step is replaced."""
    town = scene.town
    old = source_of(town, id_of(scene.race))
    keep = town.world.calendar.put(make_facts("Trail da Serra 2"), town.world.now)
    monkeypatch.setattr(merging, "lock_rows", lock)
    return _apply(scene, _change(scene, str(old), keep))


def test_a_merge_that_cannot_lock_every_team_changes_nothing(
    scene: Scene, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The change is tried again at the next read."""
    assert not _patched(scene, monkeypatch, lambda _db, _ids: False)
    with scene.town.app.sessions() as db:
        (race,) = db.scalars(select(Race)).all()
    assert race.id == id_of(scene.race)


def test_a_merge_gives_up_when_the_old_race_is_gone_after_the_lock(
    scene: Scene, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A race deleted by another request is not merged."""

    def vanish(db: Session, ids: list[UUID]) -> bool:
        db.execute(delete(Race).where(Race.id == ids[0]))
        return True

    town = scene.town
    old = town.world.calendar.put(make_facts("Trail solta"), town.world.now)
    town.sync()
    keep = town.world.calendar.put(make_facts("Trail da Serra 2"), town.world.now)
    monkeypatch.setattr(merging, "lock_rows", vanish)
    assert not _apply(scene, _change(scene, str(old), keep))
