"""Rows that are locked together are locked in one order: team, athlete, envelopes, questions."""

from sqlalchemy import Engine

from locks import watching
from people import Json
from scene import Scene
from season import join
from skadi.season.views import EnrollmentView
from vaults import QUESTIONS, Device


def _second(scene: Scene) -> tuple[Device, EnrollmentView]:
    """Bring another athlete into the team and the race."""
    admin, town = scene.admin.person, scene.town
    eva = town.person("Eva")
    admin.call("POST", f"{scene.team}/invitations", {"email": eva.email}, 201)
    eva.call("POST", "/invitations/accept", {"token": town.link(eva.email)})
    return Device(town, eva), join(eva, scene.race)


def test_refusing_locks_the_athlete_first(scene: Scene, engine: Engine) -> None:
    """The question is locked after the athlete."""
    ask: Json = {**scene.chosen, "fields": ["phone"]}
    scene.admin.person.call("POST", f"{scene.team}/envelopes/ask", ask, 204)
    (question,) = QUESTIONS.validate_json(scene.athlete.person.call("GET", "/me/questions").content)
    with watching(engine) as seen:
        scene.athlete.person.call("DELETE", f"/me/questions/{question.id}", status=204)
    assert seen.problems() == []
    assert [step.table for step in seen.taken][:2] == ["users", "data_requests"]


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
