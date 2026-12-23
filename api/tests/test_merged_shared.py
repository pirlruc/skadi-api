"""Two races of one team with the same distances merge, and the better rows stay (SKA-012)."""

from sqlalchemy import select

from merge_kit import id_of, races, source_of
from scene import Scene
from season import join
from skadi.catalog.models import Race
from skadi.season.models import Enrollment, TeamRace


def test_a_merge_with_the_same_distances_keeps_the_higher_stage_and_the_better_row(
    scene: Scene,
) -> None:
    """The old entry is higher and its athlete has the lower status, so the new row stays."""
    town, calendar, admin = scene.town, scene.town.world.calendar, scene.admin.person
    gone, old_source = id_of(scene.race), source_of(scene.town, id_of(scene.race))
    twin = calendar.races[old_source].model_copy(update={"name": "Trail da Serra 2"})
    kept_source = calendar.put(twin, town.world.now)
    town.sync()
    with town.app.sessions() as db:
        kept = db.scalars(select(Race).where(Race.source_id == kept_source)).one().id
    admin.call("PUT", scene.race, {"stage": "selected"})
    admin.call("PUT", f"{scene.team}/season/{kept}", {"stage": "selected"})
    new = join(scene.athlete.person, f"{scene.team}/season/{kept}")
    admin.call("PUT", f"{scene.team}/season/{kept}", {"stage": "candidate"})
    with town.app.sessions() as db:
        db.get_one(Enrollment, new.id).status = "approved"
        db.commit()
    calendar.merge(old_source, kept_source, town.world.now)
    town.sync()
    assert [race.id for race in races(town)] == [kept]
    with town.app.sessions() as db:
        (entry,) = db.scalars(select(TeamRace)).all()
        (enrollment,) = db.scalars(select(Enrollment)).all()
    assert (entry.race_id, entry.stage) == (kept, "selected")
    assert (enrollment.id, enrollment.status, enrollment.team_race_id) == (
        new.id,
        "approved",
        entry.id,
    )
    assert gone != kept
