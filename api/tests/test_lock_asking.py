"""Asking again and sharing over a question take the athlete first."""

from sqlalchemy import Engine

from locks import watching
from people import Json
from scene import Scene
from season import join
from skadi.season.views import EnrollmentView
from vaults import Device


def _second(scene: Scene) -> tuple[Device, EnrollmentView]:
    """Bring another athlete into the team and the race."""
    admin, town = scene.admin.person, scene.town
    eva = town.person("Eva")
    admin.call("POST", f"{scene.team}/invitations", {"email": eva.email}, 201)
    eva.call("POST", "/invitations/accept", {"token": town.link(eva.email)})
    return Device(town, eva), join(eva, scene.race)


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
