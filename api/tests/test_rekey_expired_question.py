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


def test_an_expired_question_gives_way_to_the_new_one(scene: Scene) -> None:
    """A question that ran out is replaced, not merged."""
    _ask_for_more(scene)
    scene.town.pass_time(hours=80)
    scene.admin.start_key(scene.team)
    assert _question(scene).fields == ["full_name", "tax_number"]
