"""A calendar that misbehaves."""

from uuid import UUID

from sqlalchemy import func, select

from skadi.catalog.models import Race
from tests.calendar_kit import make_facts
from tests.kit import START, Town


def test_a_calendar_that_is_down_changes_nothing(town: Town) -> None:
    """The job is repeated later, and a race that vanished in between is skipped."""
    calendar = town.world.calendar
    calendar.put(make_facts(), START)
    calendar.changed_at[UUID(int=9)] = START
    calendar.works = False
    town.work()
    calendar.works = True
    town.pass_time(minutes=1)
    town.work()
    with town.app.sessions() as db:
        assert db.scalar(select(func.count()).select_from(Race)) == 1


def test_unsafe_addresses_are_dropped(town: Town) -> None:
    """Only web addresses reach a page."""
    facts = make_facts()
    facts.regulamento_url, facts.official_url = "javascript:alert(1)", "https://example.org/"
    facts.distances[0].gpx_url = "data:text/html,x"
    town.world.calendar.put(facts, START)
    town.work()
    with town.app.sessions() as db:
        copied = db.scalars(select(Race)).one().facts
    assert (copied.regulamento_url, copied.official_url) == (None, "https://example.org/")
    assert copied.distances[0].gpx_url is None
