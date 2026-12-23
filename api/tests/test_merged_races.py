"""Two events of the scraper become one race, and the data of the teams follows (SKA-012)."""

from datetime import timedelta
from uuid import UUID, uuid4

from sqlalchemy import Engine, select

from calendar_kit import make_distance, make_facts
from kit import START, Town
from locks import watching
from log import check, read_log
from scene import Scene
from season import join
from skadi.catalog.merge import twins
from skadi.catalog.models import Race, RaceChange
from skadi.notices.models import Notice
from skadi.results.models import Result
from skadi.season.models import Enrollment, TeamRace
from skadi.social.models import Trip, Vote
from vaults import Device


def _id(path: str) -> UUID:
    """Return the id of a race from the path of its season entry."""
    return UUID(path.rsplit("/", 1)[1])


def _source(town: Town, race_id: UUID) -> UUID:
    """Return the id that the scraper uses for a race."""
    with town.app.sessions() as db:
        found = db.get_one(Race, race_id).source_id
    assert found is not None
    return found


def _races(town: Town) -> list[Race]:
    """List the races that the service has."""
    with town.app.sessions() as db:
        return list(db.scalars(select(Race)))


def _notices(town: Town, kind: str) -> list[Notice]:
    """List the notices of a kind."""
    with town.app.sessions() as db:
        return list(db.scalars(select(Notice).where(Notice.kind == kind)))


def test_a_merged_race_keeps_the_team_data(scene: Scene) -> None:
    """The row of the team survives, takes the new facts, and its envelope is asked again."""
    town, calendar = scene.town, scene.town.world.calendar
    race_id, old_source = _id(scene.race), _source(scene.town, _id(scene.race))
    scene.athlete.share(scene.race, scene.mine)
    facts = make_facts()
    keep = calendar.put(facts, town.world.now)
    calendar.merge(old_source, keep, town.world.now)
    town.sync()
    (only,) = _races(town)
    assert (only.id, only.source_id, only.withdrawn) == (race_id, keep, False)
    with town.app.sessions() as db:
        enrollment = db.scalars(select(Enrollment)).one()
    new = facts.distance(enrollment.distance_id) if enrollment.distance_id else None
    assert new is not None
    assert enrollment.distance_id != scene.mine.distance_id
    assert new.name == enrollment.distance_name == scene.mine.distance_name
    assert scene.state() == "awaiting_approval"
    assert check(read_log(scene.athlete.person))[-1].action == "merged"
    assert sorted(item.user_id for item in _notices(town, "race_merged")) == sorted(
        [scene.admin.person.id, scene.athlete.person.id]
    )
    before = len(_races(town)), len(_notices(town, "race_merged"))
    town.pass_time(hours=1)
    town.work()
    town.pass_time(days=1)
    town.work()
    assert (len(_races(town)), len(_notices(town, "race_merged"))) == before
    assert not _races(town)[0].withdrawn


def test_a_merge_locks_in_the_order_of_the_vault(scene: Scene, engine: Engine) -> None:
    """Teams, then races, then athletes, then their envelopes."""
    town, calendar = scene.town, scene.town.world.calendar
    old_source = _source(town, _id(scene.race))
    scene.athlete.share(scene.race, scene.mine)
    keep = calendar.put(make_facts(), town.world.now)
    calendar.merge(old_source, keep, town.world.now)
    with watching(engine) as seen:
        town.sync()
    assert seen.problems() == []
    assert [step.table for step in seen.taken][:3] == ["teams", "races", "users"]


def test_a_merge_before_the_kept_race_was_copied(scene: Scene) -> None:
    """The kept event is read by its id, and the old row takes it over."""
    town, calendar = scene.town, scene.town.world.calendar
    race_id, old_source = _id(scene.race), _source(scene.town, _id(scene.race))
    keep = calendar.put(make_facts("Trail da Serra"), town.world.now - timedelta(days=30))
    calendar.merge(old_source, keep, town.world.now)
    town.sync()
    (only,) = _races(town)
    assert (only.id, only.source_id) == (race_id, keep)


def _two_races(scene: Scene) -> tuple[UUID, UUID]:
    """Add a second race to the team, at the same place and day, and return both ids."""
    town, calendar, admin = scene.town, scene.town.world.calendar, scene.admin.person
    second = calendar.put(make_facts("Trail da Serra (outro)"), town.world.now)
    town.sync()
    with town.app.sessions() as db:
        other = db.scalars(select(Race).where(Race.source_id == second)).one()
    admin.call("PUT", f"{scene.team}/season/{other.id}", {"stage": "selected", "notes": "B"})
    return _id(scene.race), other.id


def test_a_merge_of_two_races_of_one_team_settles_every_clash(scene: Scene) -> None:
    """Higher stage and status win, votes keep the higher value, and the survivor's result stays."""
    town, admin = scene.town, scene.admin.person
    gone, kept = _two_races(scene)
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
        first = db.get_one(Enrollment, scene.mine.id)
        first.status = "approved"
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
    town.world.calendar.merge(_source(town, gone), _source(town, kept), town.world.now)
    town.sync()
    assert [race.id for race in _races(town)] == [kept]
    with town.app.sessions() as db:
        (entry,) = db.scalars(select(TeamRace)).all()
        assert (entry.race_id, entry.stage, entry.notes) == (kept, "selected", "B\nA")
        status = {row.user_id: row.status for row in db.scalars(select(Enrollment))}
        assert status == {rui: "approved", eva_id: "interested"}
        votes = {row.user_id: (row.race_id, row.value) for row in db.scalars(select(Vote))}
        assert votes == {rui: (kept, 2), eva_id: (kept, 0)}
        results = {row.user_id: (row.race_id, row.outcome) for row in db.scalars(select(Result))}
        assert results == {rui: (kept, "dns"), eva_id: (kept, "dnf")}
        assert db.scalars(select(Trip.team_race_id)).one() == entry.id
        assert (
            db.scalars(select(Notice.race_id).where(Notice.kind == "race_merged")).first() == kept
        )
    assert check(read_log(scene.athlete.person))[-1].action == "merged"


def test_a_merge_that_was_stored_before_is_applied_by_the_review(scene: Scene) -> None:
    """Older copies stored the change and did nothing, so the review does it now."""
    town, calendar = scene.town, scene.town.world.calendar
    race_id, old_source = _id(scene.race), _source(scene.town, _id(scene.race))
    keep = calendar.put(make_facts("Trail da Serra"), town.world.now)
    town.sync()
    with town.app.sessions() as db:
        kept = db.scalars(select(Race).where(Race.source_id == keep)).one()
        db.add(
            RaceChange(
                id=uuid4(),
                race_id=kept.id,
                kind="merged",
                old_value=str(old_source),
                new_value="",
                detected_at=town.world.now,
            )
        )
        db.commit()
    calendar.races.pop(old_source, None)
    calendar.changed_at.pop(old_source, None)
    town.pass_time(days=1)
    town.work()
    (only,) = _races(town)
    assert (only.id, only.source_id, only.withdrawn) == (race_id, keep, False)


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


def test_distances_without_a_name_are_matched_by_length() -> None:
    """The same length within half a kilometre or five percent, else nothing."""
    old, new = make_facts(), make_facts()
    new.distances = [
        make_distance(25.4, "Maratona"),
        make_distance(12.9, "Curta"),
        make_distance(60.0, "Ultra"),
    ]
    found = twins(old, new)
    longest, short = old.distances
    assert found[longest.id] == new.distances[0].id
    assert found[short.id] is None
    renamed = make_facts()
    renamed.distances = [make_distance(12.2, "Rápida")]
    assert twins(old, renamed)[short.id] == renamed.distances[0].id
