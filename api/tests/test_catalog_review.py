"""The daily review of the calendar, and the life signs of the worker."""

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
