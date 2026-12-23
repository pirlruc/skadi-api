"""A merge when the copies of the events are missing or stored, and how distances match."""

from datetime import timedelta
from uuid import uuid4

from sqlalchemy import select

from calendar_kit import make_facts
from merge_kit import id_of, races, source_of
from scene import Scene
from skadi.catalog.models import Race, RaceChange


def test_a_merge_before_the_kept_race_was_copied(scene: Scene) -> None:
    """The kept event is read by its id, and the old row takes it over."""
    town, calendar = scene.town, scene.town.world.calendar
    race_id, old_source = id_of(scene.race), source_of(scene.town, id_of(scene.race))
    keep = calendar.put(make_facts("Trail da Serra"), town.world.now - timedelta(days=30))
    calendar.merge(old_source, keep, town.world.now)
    town.sync()
    (only,) = races(town)
    assert (only.id, only.source_id) == (race_id, keep)


def test_a_merge_that_was_stored_before_is_applied_by_the_review(scene: Scene) -> None:
    """Older copies stored the change and did nothing, so the review does it now."""
    town, calendar = scene.town, scene.town.world.calendar
    race_id, old_source = id_of(scene.race), source_of(scene.town, id_of(scene.race))
    keep = calendar.put(make_facts("Trail da Serra"), town.world.now)
    town.sync()
    with town.app.sessions() as db:
        kept = db.scalars(select(Race).where(Race.source_id == keep)).one()
        db.add(
            RaceChange(
                id=uuid4(),
                race_id=kept.id,
                kind="merged",
                old_value=str(old_source),
                new_value="",
                detected_at=town.world.now,
            )
        )
        db.commit()
    calendar.races.pop(old_source, None)
    calendar.changed_at.pop(old_source, None)
    town.pass_time(days=1)
    town.work()
    (only,) = races(town)
    assert (only.id, only.source_id, only.withdrawn) == (race_id, keep, False)
