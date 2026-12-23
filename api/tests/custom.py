"""Races that tests add and list."""

from pydantic import TypeAdapter

from people import Json, Person, Value
from skadi.catalog.views import RaceCard

CARDS = TypeAdapter(list[RaceCard])


def custom(**changes: Value | list[dict[str, str]]) -> Json:
    """Build a race that a team adds."""
    distance: dict[str, str] = {"name": "Corrida", "distance_km": "10"}
    phase = {
        "phase_name": "Única",
        "opens_at": "2027-01-01T00:00:00Z",
        "closes_at": "2027-05-01T00:00:00Z",
        "price_eur": "7.50",
    }
    return {
        "name": "10 km da Aldeia 2027",
        "event_type": "road",
        "municipality": "Mafra",
        "district": "Lisboa",
        "start_date": "2027-05-09",
        "start_time": "09:30",
        "distances": [distance],
        "phases": [phase],
        **changes,
    }


def cards(person: Person, team: str, query: str = "") -> list[RaceCard]:
    """List races."""
    return CARDS.validate_json(person.call("GET", f"{team}/races{query}").content)
