"""Two events of the scraper become one race, and the data of the teams follows (SKA-012)."""

from sqlalchemy import Engine

from calendar_kit import make_facts
from locks import watching
from merge_kit import id_of, source_of
from scene import Scene


def test_a_merge_locks_in_the_order_of_the_vault(scene: Scene, engine: Engine) -> None:
    """Teams, then races, then athletes, then their envelopes."""
    town, calendar = scene.town, scene.town.world.calendar
    old_source = source_of(town, id_of(scene.race))
    scene.athlete.share(scene.race, scene.mine)
    keep = calendar.put(make_facts(), town.world.now)
    calendar.merge(old_source, keep, town.world.now)
    with watching(engine) as seen:
        town.sync()
    assert seen.problems() == []
    assert [step.table for step in seen.taken][:3] == ["teams", "races", "users"]
