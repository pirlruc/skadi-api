"""Rows that are locked together are locked in one order: team, athlete, envelopes, questions."""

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
