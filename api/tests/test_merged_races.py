"""Two events of the scraper become one race, and the data of the teams follows (SKA-012)."""

from uuid import UUID

from sqlalchemy import select

from calendar_kit import make_facts
from log import check, read_log
from merge_kit import id_of, notices, races, source_of
from scene import Scene
from skadi.catalog.facts import Facts
from skadi.season.models import Enrollment


def _merged(scene: Scene) -> tuple[UUID, UUID, Facts]:
    """Share an envelope, merge the race of the team into a new event, and read the calendar."""
    town, calendar = scene.town, scene.town.world.calendar
    race_id, old_source = id_of(scene.race), source_of(scene.town, id_of(scene.race))
    scene.athlete.share(scene.race, scene.mine)
    facts = make_facts()
    keep = calendar.put(facts, town.world.now)
    calendar.merge(old_source, keep, town.world.now)
    town.sync()
    return race_id, keep, facts


def test_a_merged_race_keeps_the_team_data(scene: Scene) -> None:
    """The row of the team survives, takes the new facts, and its envelope is asked again."""
    race_id, keep, facts = _merged(scene)
    (only,) = races(scene.town)
    assert (only.id, only.source_id, only.withdrawn) == (race_id, keep, False)
    with scene.town.app.sessions() as db:
        enrollment = db.scalars(select(Enrollment)).one()
    new = facts.distance(enrollment.distance_id) if enrollment.distance_id else None
    assert new is not None
    assert enrollment.distance_id != scene.mine.distance_id
    assert new.name == enrollment.distance_name == scene.mine.distance_name
    assert scene.state() == "awaiting_approval"


def test_a_merge_is_logged_noticed_and_done_once(scene: Scene) -> None:
    """The athlete sees `merged`, the team gets one notice each, and a later read adds nothing."""
    town = scene.town
    _merged(scene)
    assert check(read_log(scene.athlete.person))[-1].action == "merged"
    assert sorted(item.user_id for item in notices(town, "race_merged")) == sorted(
        [scene.admin.person.id, scene.athlete.person.id]
    )
    before = len(races(town)), len(notices(town, "race_merged"))
    town.pass_time(hours=1)
    town.work()
    town.pass_time(days=1)
    town.work()
    assert (len(races(town)), len(notices(town, "race_merged"))) == before
    assert not races(town)[0].withdrawn
