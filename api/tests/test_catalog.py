"""Races as a team sees them."""

from uuid import uuid4

from pydantic import TypeAdapter

from skadi.catalog.routes import ChangeView
from skadi.catalog.source import Elevation
from skadi.catalog.views import RaceView
from tests.calendar_kit import make_facts
from tests.custom import cards
from tests.kit import START, Town

NEWS = TypeAdapter(list[ChangeView])


def test_lists_and_shows_races(town: Town) -> None:
    """The list starts today and holds what a client needs to filter."""
    ana = town.person("Ana")
    team = town.team(ana)
    calendar = town.world.calendar
    ident = calendar.put(make_facts(), START)
    calendar.put(make_facts("Passada", START.date().replace(year=2026)), START)
    town.sync()
    (card,) = cards(ana, team)
    assert [item.distance_km for item in card.distances] == [12.0, 25.0]
    assert (str(card.price_from_eur), card.custom) == ("18.00", False)
    assert len(cards(ana, team, "?first=2026-01-01")) == 2
    assert [c.name for c in cards(ana, team, "?first=2026-01-01&last=2026-12-31")] == ["Passada"]
    path = f"{team}/races/{card.id}"
    assert ana.get(path, RaceView).facts.municipality == "Sintra"
    calendar.report(ident, "guia_added", town.world.now, "https://example.org/guia.pdf")
    town.sync()
    news = NEWS.validate_json(ana.call("GET", f"{path}/changes").content)
    assert [item.kind for item in news] == ["guia_added"]


def test_height_profile(town: Town) -> None:
    """It comes from the calendar, and only for a distance of the race."""
    ana = town.person("Ana")
    team = town.team(ana)
    town.world.calendar.put(make_facts(), START)
    town.sync()
    (card,) = cards(ana, team)
    path = f"{team}/races/{card.id}/distances/{{}}/elevation"
    known = path.format(card.distances[0].id)
    assert ana.get(known, Elevation).samples[1] == (12.5, 480)
    assert ana.refused("GET", path.format(uuid4()), status=404) == "not_found"
    town.world.calendar.works = False
    assert ana.refused("GET", known, status=503) == "calendar_down"
