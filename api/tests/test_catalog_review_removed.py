"""The copy of the race calendar."""

from datetime import timedelta
from uuid import UUID

from sqlalchemy import select

from calendar_kit import make_facts
from kit import START, Town
from skadi.catalog.models import Race


def _race(town: Town, source_id: UUID) -> Race:
    """Return the copy of a race."""
    with town.app.sessions() as db:
        return db.scalars(select(Race).where(Race.source_id == source_id)).one()


def test_the_daily_review_finds_removed_and_missed_races(town: Town) -> None:
    """An empty list is an accident of the calendar and removes nothing."""
    calendar = town.world.calendar
    kept, removed = calendar.put(make_facts(), START), calendar.put(make_facts("Outra"), START)
    town.work()
    del calendar.races[removed], calendar.changed_at[removed]
    missed = calendar.put(make_facts("Perdida"), START - timedelta(days=9))
    town.pass_time(days=1)
    town.work()
    assert _race(town, removed).withdrawn
    assert not _race(town, kept).withdrawn
    assert _race(town, missed).facts.name == "Perdida"
    calendar.put(make_facts("Outra"), town.world.now, removed)
    town.pass_time(days=1)
    town.work()
    assert not _race(town, removed).withdrawn
    calendar.changed_at.clear()
    town.pass_time(days=1)
    town.work()
    assert not _race(town, kept).withdrawn
