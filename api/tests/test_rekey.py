"""What happens to shared data when people come and go."""

from skadi.vault.key_routes import KeyView
from tests.log import check, read_log
from tests.scene import Scene


def test_a_new_key_asks_everybody_again(scene: Scene) -> None:
    """The old envelopes are gone, and the question waits for the new key."""
    scene.athlete.share(scene.race, scene.mine)
    scene.admin.start_key(scene.team)
    assert scene.state() == "awaiting_approval"
    assert check(read_log(scene.athlete.person))[-1].action == "rekeyed"
    scene.town.work()
    assert "chave da equipa mudou" in scene.town.world.mails[-1].text
    scene.athlete.share(scene.race, scene.mine)
    assert scene.state() == "ready"


def test_leaving_the_team_ends_the_sharing(scene: Scene) -> None:
    """Also when the account of an admin is deleted."""
    admin, athlete = scene.admin.person, scene.athlete.person
    scene.athlete.share(scene.race, scene.mine)
    athlete.call("DELETE", f"{scene.team}/members/{athlete.id}", status=204)
    assert check(read_log(athlete))[-1].action == "revoked"
    assert scene.state() == "missing"
    second = scene.town.person("Eva")
    admin.call("POST", f"{scene.team}/invitations", {"email": second.email, "role": "admin"}, 201)
    second.call("POST", "/invitations/accept", {"token": scene.town.link(second.email)})
    admin.call("POST", "/auth/me/delete", {"password": "uma palavra comprida"}, 204)
    assert second.get(f"{scene.team}/key", KeyView).usable is False
