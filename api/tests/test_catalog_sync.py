"""The copy of the race calendar."""

from datetime import timedelta
from uuid import UUID

import pytest
from sqlalchemy import select

from calendar_kit import make_facts
from kit import START, Town
from skadi.catalog import sync
from skadi.catalog.models import Race, RaceChange


def _race(town: Town, source_id: UUID) -> Race:
    """Return the copy of a race."""
    with town.app.sessions() as db:
        return db.scalars(select(Race).where(Race.source_id == source_id)).one()


def _news(town: Town) -> list[str]:
    """Return the kinds of news that were kept."""
    with town.app.sessions() as db:
        return list(db.scalars(select(RaceChange.kind).order_by(RaceChange.detected_at)))


def test_only_changed_races_are_read_again(town: Town) -> None:
    """A second read without changes writes nothing."""
    calendar = town.world.calendar
    first = calendar.put(make_facts(), START)
    second = calendar.put(make_facts("Corrida do Tejo"), START)
    town.work()
    before = _race(town, first).updated_at
    town.pass_time(hours=3)
    town.work()
    town.pass_time(hours=3)
    calendar.asked.clear()
    town.work()
    assert not [path for path in calendar.asked if path.startswith("/events/") and "-" in path]
    changed = make_facts("Corrida do Tejo")
    changed.status = "cancelled"
    calendar.put(changed, town.world.now, second)
    town.sync()
    assert _race(town, second).facts.status == "cancelled"
    assert _race(town, first).updated_at == before


def test_a_repeated_change_is_kept_once(town: Town) -> None:
    """Reads overlap, because the calendar can publish a change late."""
    calendar = town.world.calendar
    ident = calendar.put(make_facts(), START)
    town.work()
    town.pass_time(minutes=20)
    calendar.report(ident, "gpx_added", START - timedelta(minutes=30))
    calendar.report(UUID(int=7), "gpx_added", START)
    town.work()
    assert _news(town) == ["gpx_added"]
    town.pass_time(minutes=20)
    town.work()
    assert _news(town) == ["gpx_added"]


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


def test_a_bad_listing_does_not_withdraw_most_of_the_calendar(town: Town) -> None:
    """One bad answer of the calendar must not hide races from every team."""
    calendar = town.world.calendar
    ids = [calendar.put(make_facts(f"Prova {number}"), START) for number in range(4)]
    town.work()
    for gone in ids[1:]:
        del calendar.races[gone], calendar.changed_at[gone]
    town.pass_time(days=1)
    town.work()
    assert not [ident for ident in ids if _race(town, ident).withdrawn]


def test_the_worker_shows_life_while_it_copies_races(
    town: Town, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A long copy beats between races, so the health check does not fail on it."""
    beats: list[int] = []
    monkeypatch.setattr(sync, "beat", lambda: beats.append(1))
    for number in range(3):
        town.world.calendar.put(make_facts(f"Prova {number}"), START)
    town.work()
    assert len(beats) >= 3
