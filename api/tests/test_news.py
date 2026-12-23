"""News about races, and reminders."""

from datetime import timedelta
from uuid import UUID

from skadi.notices.routes import NoticePage
from tests.calendar_kit import make_facts, make_window
from tests.kit import START, Town
from tests.people import Person
from tests.season import choose, join


def _kinds(person: Person) -> list[str]:
    """Return the kinds of the notices, latest first."""
    return [item.kind for item in person.get("/me/notices", NoticePage).items]


def test_athletes_hear_about_changes(town: Town) -> None:
    """Only the ones who go, and only for news that has a text."""
    ana, rui = town.person("Ana"), town.person("Rui")
    team = town.team(ana, rui)
    race = choose(town, ana, team)
    join(rui, race)
    (ident,) = town.world.calendar.races
    town.world.calendar.report(ident, "date_changed", town.world.now)
    town.world.calendar.report(ident, "something_new", town.world.now)
    town.sync()
    town.sync()
    assert _kinds(rui) == ["date_changed", "race_selected"]
    assert _kinds(ana) == []
    assert "nova data" in town.world.mails[-1].text


def test_a_deadline_reminds_who_is_missing(town: Town) -> None:
    """Two days before, once."""
    ana, rui = town.person("Ana"), town.person("Rui")
    team = town.team(ana, rui)
    deadline = (START + timedelta(days=5)).isoformat()
    join(ana, choose(town, ana, team, terms={"deadline": deadline}))
    town.pass_time(days=2)
    town.work()
    assert "deadline" not in _kinds(rui)
    for _ in range(2):
        town.pass_time(days=1, hours=1)
        town.work()
    assert _kinds(rui).count("deadline") == 1
    assert "deadline" not in _kinds(ana)


def test_admins_hear_before_a_price_rises(town: Town) -> None:
    """While somebody still waits for the enrollment."""
    ana, rui = town.person("Ana"), town.person("Rui")
    team = town.team(ana, rui)
    facts, change = make_facts(), START + timedelta(days=1)
    facts.enrollment_windows = [
        make_window(START - timedelta(days=1), change, "15.00"),
        make_window(change, change + timedelta(days=9), "20.00"),
    ]
    join(rui, choose(town, ana, team, facts))
    town.pass_time(hours=1)
    town.work()
    assert _kinds(ana) == ["price_rise"]
    assert _kinds(rui) == ["race_selected"]
    assert UUID(str(ana.get("/me/notices", NoticePage).items[0].race_id))
