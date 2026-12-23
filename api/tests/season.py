"""Steps that the tests of the season share."""

from datetime import timedelta

from pydantic import TypeAdapter

from skadi.catalog.facts import Facts
from skadi.season.views import EnrollmentView, SeasonCard, SeasonRace
from tests.calendar_kit import make_facts
from tests.custom import cards
from tests.kit import Town
from tests.people import Json, Person

ENROLLMENTS = TypeAdapter(list[EnrollmentView])
SEASON = TypeAdapter(list[SeasonCard])


def choose(
    town: Town, admin: Person, team: str, facts: Facts | None = None, terms: Json | None = None
) -> str:
    """Publish a race, copy it, and add it to the season. Returns its path."""
    race = facts or make_facts()
    town.world.calendar.put(race, town.world.now)
    town.sync()
    (found,) = [card for card in cards(admin, team) if card.name == race.name]
    path = f"{team}/season/{found.id}"
    admin.send("PUT", path, terms or {}, SeasonRace)
    return path


def join(athlete: Person, race: str, distance: int = 0, federated: bool = False) -> EnrollmentView:
    """Sign up for one of the distances, the first by default."""
    team, _, race_id = race.partition("/season/")
    (card,) = [card for card in cards(athlete, team) if str(card.id) == race_id]
    body: Json = {"distance_id": str(card.distances[distance].id), "federated": federated}
    return athlete.send("PUT", f"{race}/me", body, EnrollmentView)


def rows(admin: Person, race: str) -> dict[str, EnrollmentView]:
    """Return the enrollments of a race by alias."""
    reply = admin.call("GET", f"{race}/enrollments")
    return {row.alias: row for row in ENROLLMENTS.validate_json(reply.content)}


def calendar(person: Person, team: str, year: int = 2027) -> list[SeasonCard]:
    """Return the season of a team."""
    return SEASON.validate_json(person.call("GET", f"{team}/season?year={year}").content)


def race_of_two(town: Town) -> tuple[Person, Person, str, str]:
    """Return an admin, an athlete, their team, and the race in three days that the athlete runs."""
    ana, rui = town.person("Ana"), town.person("Rui")
    team = town.team(ana, rui)
    chosen = choose(town, ana, team, make_facts(start=town.world.now.date() + timedelta(days=3)))
    join(rui, chosen)
    return ana, rui, team, chosen.replace("/season/", "/races/")
