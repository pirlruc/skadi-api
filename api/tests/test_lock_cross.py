"""The checker of the order, and a revoke that meets an expiry."""

from uuid import UUID

from sqlalchemy import Engine

from crossing import cross
from locks import Recorder
from scene import Scene
from season import join
from skadi.season.views import EnrollmentView
from skadi.vault.expiry import expire
from vaults import Device


def _second(scene: Scene) -> tuple[Device, EnrollmentView]:
    """Bring another athlete into the team and the race."""
    admin, town = scene.admin.person, scene.town
    eva = town.person("Eva")
    admin.call("POST", f"{scene.team}/invitations", {"email": eva.email}, 201)
    eva.call("POST", "/invitations/accept", {"token": town.link(eva.email)})
    return Device(town, eva), join(eva, scene.race)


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
