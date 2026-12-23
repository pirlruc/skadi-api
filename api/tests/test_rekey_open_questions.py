"""A new team key and the open questions of athletes."""

from people import Json
from scene import Scene
from skadi.vault.question_routes import QuestionView
from vaults import QUESTIONS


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
