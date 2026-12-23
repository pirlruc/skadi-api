"""What happens to shared data when people come and go."""

from skadi.vault.key_routes import KeyView
from skadi.vault.question_routes import QuestionView
from tests.log import check, read_log
from tests.people import Json
from tests.scene import Scene
from tests.vaults import QUESTIONS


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


def _ask_for_more(scene: Scene) -> None:
    """Share, and then have the team ask for one more field."""
    scene.athlete.share(scene.race, scene.mine)
    ask: Json = {**scene.chosen, "fields": ["phone"]}
    scene.admin.person.call("POST", f"{scene.team}/envelopes/ask", ask, 204)


def _question(scene: Scene) -> QuestionView:
    """Return the only open question of the athlete."""
    (only,) = QUESTIONS.validate_json(scene.athlete.person.call("GET", "/me/questions").content)
    return only


def test_a_new_key_joins_an_open_question_with_the_envelope(scene: Scene) -> None:
    """An envelope and a question for the same enrollment become one question with both."""
    _ask_for_more(scene)
    before = _question(scene)
    scene.admin.start_key(scene.team)
    after = _question(scene)
    assert scene.state() == "awaiting_approval"
    assert after.fields == ["full_name", "phone", "tax_number"]
    assert after.expires_at > before.expires_at


def test_removing_an_admin_with_an_envelope_and_a_question(scene: Scene) -> None:
    """The key is retired, and that used to fail with a server error."""
    admin = scene.admin.person
    _ask_for_more(scene)
    second = scene.town.person("Eva")
    admin.call("POST", f"{scene.team}/invitations", {"email": second.email, "role": "admin"}, 201)
    second.call("POST", "/invitations/accept", {"token": scene.town.link(second.email)})
    admin.call("DELETE", f"{scene.team}/members/{second.id}", status=204)
    assert _question(scene).fields == ["full_name", "phone", "tax_number"]


def test_an_expired_question_gives_way_to_the_new_one(scene: Scene) -> None:
    """A question that ran out is replaced, not merged."""
    _ask_for_more(scene)
    scene.town.pass_time(hours=80)
    scene.admin.start_key(scene.team)
    assert _question(scene).fields == ["full_name", "tax_number"]
