"""Rows that are locked together are locked in one order: team, athlete, envelopes, questions."""

from uuid import UUID

from sqlalchemy import Engine

from skadi.season.views import EnrollmentView
from skadi.vault.drops import expire
from tests.locks import Recorder, cross, watching
from tests.people import Json
from tests.scene import Scene
from tests.season import join
from tests.vaults import QUESTIONS, Device


def _second(scene: Scene) -> tuple[Device, EnrollmentView]:
    """Bring another athlete into the team and the race."""
    admin, town = scene.admin.person, scene.town
    eva = town.person("Eva")
    admin.call("POST", f"{scene.team}/invitations", {"email": eva.email}, 201)
    eva.call("POST", "/invitations/accept", {"token": town.link(eva.email)})
    return Device(town, eva), join(eva, scene.race)


def test_revoke_locks_the_athlete_first(scene: Scene, engine: Engine) -> None:
    """The envelope is locked after the athlete, as every other path does."""
    ident = scene.athlete.share(scene.race, scene.mine)
    with watching(engine) as seen:
        scene.athlete.person.call("DELETE", f"/me/envelopes/{ident}", status=204)
    assert seen.problems() == []
    assert [step.table for step in seen.taken][:2] == ["users", "envelopes"]


def test_opening_locks_the_athletes_in_order(scene: Scene, engine: Engine) -> None:
    """Two athletes, and the envelopes are locked before they are marked as opened."""
    other, theirs = _second(scene)
    scene.athlete.share(scene.race, scene.mine)
    other.share(scene.race, theirs)
    both: Json = {"enrollment_ids": [str(scene.mine.id), str(theirs.id)]}
    with watching(engine) as seen:
        scene.admin.person.call("POST", f"{scene.team}/envelopes/open", both)
    assert seen.problems() == []
    tables = [step.table for step in seen.taken]
    assert "envelopes" in tables
    assert tables.index("envelopes") > tables.index("users")


def test_refusing_locks_the_athlete_first(scene: Scene, engine: Engine) -> None:
    """The question is locked after the athlete."""
    ask: Json = {**scene.chosen, "fields": ["phone"]}
    scene.admin.person.call("POST", f"{scene.team}/envelopes/ask", ask, 204)
    (question,) = QUESTIONS.validate_json(scene.athlete.person.call("GET", "/me/questions").content)
    with watching(engine) as seen:
        scene.athlete.person.call("DELETE", f"/me/questions/{question.id}", status=204)
    assert seen.problems() == []
    assert [step.table for step in seen.taken][:2] == ["users", "data_requests"]


def test_asking_locks_the_athlete_before_the_question(scene: Scene, engine: Engine) -> None:
    """A new question replaces the old one, and the athlete is locked first."""
    ask: Json = {**scene.chosen, "fields": ["phone"]}
    scene.admin.person.call("POST", f"{scene.team}/envelopes/ask", ask, 204)
    scene.town.pass_time(minutes=5)
    with watching(engine) as seen:
        scene.admin.person.call("POST", f"{scene.team}/envelopes/ask", ask, 204)
    assert seen.problems() == []
    assert [step.table for step in seen.taken][:3] == ["teams", "users", "data_requests"]


def test_sharing_over_a_question_locks_in_order(scene: Scene, engine: Engine) -> None:
    """A share ends the envelope and the question of the athlete."""
    scene.athlete.share(scene.race, scene.mine)
    ask: Json = {**scene.chosen, "fields": ["phone"]}
    scene.admin.person.call("POST", f"{scene.team}/envelopes/ask", ask, 204)
    with watching(engine) as seen:
        scene.athlete.share(scene.race, scene.mine)
    assert seen.problems() == []


def test_retiring_the_key_locks_athlete_by_athlete(scene: Scene, engine: Engine) -> None:
    """A new team key drops every envelope, one athlete at a time."""
    other, theirs = _second(scene)
    scene.athlete.share(scene.race, scene.mine)
    other.share(scene.race, theirs)
    with watching(engine) as seen:
        scene.admin.start_key(scene.team)
    assert seen.problems() == []


def test_expiry_locks_athlete_by_athlete(scene: Scene, engine: Engine) -> None:
    """The worker drops what ended, in the same order."""
    other, theirs = _second(scene)
    scene.athlete.share(scene.race, scene.mine, hours=2)
    other.share(scene.race, theirs, hours=2)
    scene.town.pass_time(hours=3)
    with watching(engine) as seen:
        scene.town.work()
    assert seen.problems() == []
    assert [step.table for step in seen.taken].count("envelopes") >= 2


def test_the_order_check_notices_a_wrong_order() -> None:
    """The check itself fails on an envelope that is locked before its athlete."""
    seen = Recorder()
    seen.see("SELECT id FROM envelopes WHERE id = %(id)s FOR UPDATE", {"id": UUID(int=1)})
    seen.see("SELECT id FROM users WHERE id = %(id)s FOR NO KEY UPDATE", {"id": UUID(int=1)})
    assert seen.problems() == ["envelopes before the athlete"]


def test_a_revoke_and_an_expiry_do_not_deadlock(scene: Scene, engine: Engine) -> None:
    """Revoke held after its first lock, while the worker drops the same envelope."""
    ident = scene.athlete.share(scene.race, scene.mine, hours=2)
    scene.town.pass_time(hours=3)
    person = scene.athlete.person

    def revoke() -> None:
        reply = person.http.delete(
            f"/api/v1/me/envelopes/{ident}", headers={"x-csrf-token": person.csrf}
        )
        assert reply.status_code in (204, 404)

    def work() -> None:
        with scene.town.app.sessions() as db:
            expire(scene.town.app, db, {})
            db.commit()

    errors = cross(engine, revoke, work)
    assert [error for error in errors if "deadlock" in repr(error).lower()] == []
    assert errors == []
    assert scene.state() == "missing"
