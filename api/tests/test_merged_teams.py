"""Two teams, each on one of the two races, and the data of the old race that has to move."""

from sqlalchemy import select

from calendar_kit import make_facts
from merge_kit import id_of, races, source_of
from scene import Scene
from season import choose, rows
from skadi.season.models import TeamRace


def test_a_team_that_was_only_on_the_old_race_moves_to_the_kept_one(scene: Scene) -> None:
    """Another team already keeps the kept race. The envelope of the old race is asked again."""
    town, calendar = scene.town, scene.town.world.calendar
    old_source = source_of(town, id_of(scene.race))
    bob = town.person("Bob")
    other = town.team(bob)
    kept = id_of(choose(town, bob, other, make_facts("Trail da Serra 2")))
    scene.athlete.share(scene.race, scene.mine)
    calendar.merge(old_source, source_of(town, kept), town.world.now)
    town.sync()
    assert [race.id for race in races(town)] == [kept]
    with town.app.sessions() as db:
        entries = db.scalars(select(TeamRace)).all()
    assert {entry.race_id for entry in entries} == {kept}
    assert len(entries) == 2
    after = rows(scene.admin.person, f"{scene.team}/season/{kept}")
    assert after["Rui"].data == "awaiting_approval"
