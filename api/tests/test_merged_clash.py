"""Two races of one team merge, and every clash between their rows is settled (SKA-012)."""

from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from calendar_kit import make_facts
from kit import START
from log import check, read_log
from merge_kit import id_of, races, source_of
from scene import Scene
from season import join
from skadi.catalog.models import Race
from skadi.results.models import Result
from skadi.season.models import Enrollment, TeamRace
from skadi.social.models import Trip, Vote
from vaults import Device


def _two_races(scene: Scene) -> tuple[UUID, UUID]:
    """Add a second race to the team, at the same place and day, and return both ids."""
    town, calendar, admin = scene.town, scene.town.world.calendar, scene.admin.person
    second = calendar.put(make_facts("Trail da Serra (outro)"), town.world.now)
    town.sync()
    with town.app.sessions() as db:
        other = db.scalars(select(Race).where(Race.source_id == second)).one()
    admin.call("PUT", f"{scene.team}/season/{other.id}", {"stage": "selected", "notes": "B"})
    return id_of(scene.race), other.id


def _clash(scene: Scene, gone: UUID, kept: UUID) -> UUID:
    """Give both races of the team an enrollment, votes, results, and a trip. Return Eva's id."""
    town, admin = scene.town, scene.admin.person
    team_id = UUID(scene.team.removeprefix("/teams/"))
    eva = Device(town, town.person("Eva"))
    admin.call("POST", f"{scene.team}/invitations", {"email": eva.person.email}, 201)
    eva.person.call("POST", "/invitations/accept", {"token": town.link(eva.person.email)})
    join(eva.person, scene.race)
    second = join(scene.athlete.person, f"{scene.team}/season/{kept}")
    scene.athlete.share(f"{scene.team}/season/{kept}", second)
    admin.call("PUT", scene.race, {"stage": "candidate", "notes": "A"})
    rui, eva_id = scene.athlete.person.id, eva.person.id
    with town.app.sessions() as db:
        db.get_one(Enrollment, scene.mine.id).status = "approved"
        db.add_all(
            [
                Vote(team_id=team_id, race_id=gone, user_id=rui, value=1),
                Vote(team_id=team_id, race_id=kept, user_id=rui, value=2),
                Vote(team_id=team_id, race_id=gone, user_id=eva_id, value=0),
                _result(team_id, gone, rui, "dnf"),
                _result(team_id, kept, rui, "dns"),
                _result(team_id, gone, eva_id, "dnf"),
            ]
        )
        entry = db.scalars(select(TeamRace).where(TeamRace.race_id == gone)).one()
        db.add(
            Trip(team_race_id=entry.id, user_id=rui, kind="car", place="Lisboa", places=3, notes="")
        )
        db.commit()
    return eva_id


def _rows(db: Session) -> dict[str, object]:
    """Read what the clash leaves: statuses, votes, results, and the entry of the trip."""
    return {
        "status": {row.user_id: row.status for row in db.scalars(select(Enrollment))},
        "votes": {row.user_id: (row.race_id, row.value) for row in db.scalars(select(Vote))},
        "results": {row.user_id: (row.race_id, row.outcome) for row in db.scalars(select(Result))},
        "trip": db.scalars(select(Trip.team_race_id)).one(),
    }


def test_a_merge_of_two_races_of_one_team_settles_every_clash(scene: Scene) -> None:
    """Higher stage and status win, votes keep the higher value, and the survivor's result stays."""
    town = scene.town
    gone, kept = _two_races(scene)
    eva_id = _clash(scene, gone, kept)
    rui = scene.athlete.person.id
    town.world.calendar.merge(source_of(town, gone), source_of(town, kept), town.world.now)
    town.sync()
    assert [race.id for race in races(town)] == [kept]
    with town.app.sessions() as db:
        (entry,) = db.scalars(select(TeamRace)).all()
        assert (entry.race_id, entry.stage, entry.notes) == (kept, "selected", "B\nA")
        assert _rows(db) == {
            "status": {rui: "approved", eva_id: "interested"},
            "votes": {rui: (kept, 2), eva_id: (kept, 0)},
            "results": {rui: (kept, "dns"), eva_id: (kept, "dnf")},
            "trip": entry.id,
        }
    assert check(read_log(scene.athlete.person))[-1].action == "merged"


def _result(team_id: UUID, race_id: UUID, user_id: UUID, outcome: str) -> Result:
    """Build a result that did not finish."""
    return Result(
        team_id=team_id,
        user_id=user_id,
        race_id=race_id,
        distance_name="Trail Longo",
        distance_km=25.0,
        outcome=outcome,
        category="",
        confirmed=True,
        created_at=START,
    )
