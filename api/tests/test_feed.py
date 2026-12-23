"""The personal calendar."""

from datetime import UTC, date, datetime, timedelta

from skadi.notices.ics import Appointment, calendar
from skadi.notices.settings_routes import ChannelsView
from tests.calendar_kit import make_facts
from tests.kit import START, Town
from tests.people import Person
from tests.season import choose, join


def _feed(person: Person, status: int = 200) -> str:
    """Read the calendar without a session, like a calendar app."""
    url = person.get("/me/notices/settings", ChannelsView).calendar_url
    assert url is not None
    return person.call("GET", url.partition("/api/v1")[2], status=status).text


def test_the_calendar_has_races_and_deadlines(town: Town) -> None:
    """A race without a deadline that the person skips is not shown."""
    ana = town.person("Ana")
    team = town.team(ana)
    deadline = (START + timedelta(days=5)).isoformat()
    join(ana, choose(town, ana, team, make_facts("Trail, o Primeiro")))
    choose(town, ana, team, make_facts("Segunda"), {"deadline": deadline})
    choose(town, ana, team, make_facts("Terceira"))
    assert ana.get("/me/notices/settings", ChannelsView).calendar_url is None
    ana.send("POST", "/me/notices/calendar", None, ChannelsView)
    text = _feed(ana)
    assert "SUMMARY:Trail\\, o Primeiro\r\n" in text
    assert "DTSTART;VALUE=DATE:20270411\r\n" in text
    assert "SUMMARY:Prazo: Segunda\r\n" in text
    assert "DTSTART:20270115T120000Z\r\n" in text
    assert "Terceira" not in text
    assert "Ana" not in text


def test_a_new_address_replaces_the_old_one(town: Town) -> None:
    """The address is the only key, so it can be changed."""
    ana = town.person("Ana")
    first = ana.send("POST", "/me/notices/calendar", None, ChannelsView).calendar_url
    second = ana.send("POST", "/me/notices/calendar", None, ChannelsView).calendar_url
    assert first is not None
    assert first != second
    old = first.partition("/api/v1")[2]
    assert ana.refused("GET", old, status=404) == "not_found"
    assert ana.refused("GET", "/calendar/abc.ics", status=404) == "not_found"
    ana.call("DELETE", "/me/notices/calendar", status=204)
    assert ana.get("/me/notices/settings", ChannelsView).calendar_url is None


def test_long_lines_are_folded_between_characters() -> None:
    """A line has at most 75 bytes."""
    title = "São João da Pesqueira " * 8
    start = datetime(2027, 1, 1, tzinfo=UTC)
    text = calendar(
        "X", [Appointment("1", title, "", "https://example.org", date(2027, 1, 1), start)]
    )
    assert max(len(line.encode()) for line in text.split("\r\n")) <= 75
    assert title.strip() in text.replace("\r\n ", "")
