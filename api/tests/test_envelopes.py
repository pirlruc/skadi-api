"""Athletes share, admins read, and the server deletes."""

from tests import reference as ref
from tests.people import Json
from tests.scene import Scene
from tests.vaults import DETAILS, ENVELOPES, QUESTIONS, SHARED, read_envelope


def test_an_admin_reads_what_an_athlete_shared(scene: Scene) -> None:
    """Sharing on sign-up works while the athlete is offline later."""
    assert scene.state() == "missing"
    scene.athlete.share(scene.race, scene.mine, hours=20 * 24)
    assert scene.state() == "ready"
    admin = scene.admin.person
    path = f"{scene.team}/envelopes/open"
    (envelope,) = ENVELOPES.validate_json(admin.call("POST", path, scene.chosen).content)
    assert read_envelope(scene.key, envelope).rstrip() == ref.canonical({"fields": DETAILS})
    assert scene.athlete.person.refused("POST", path, scene.chosen) == "admin_only"
    (shared,) = SHARED.validate_json(scene.athlete.person.call("GET", "/me/envelopes").content)
    assert shared.opened_at is not None


def test_an_athlete_answers_a_question(scene: Scene) -> None:
    """The question goes away with the answer."""
    ask: Json = {**scene.chosen, "fields": ["full_name", "phone"]}
    scene.admin.person.call("POST", f"{scene.team}/envelopes/ask", ask, 204)
    assert scene.state() == "awaiting_approval"
    athlete = scene.athlete.person
    (question,) = QUESTIONS.validate_json(athlete.call("GET", "/me/questions").content)
    assert question.fields == ["full_name", "phone"]
    scene.athlete.share(scene.race, scene.mine)
    assert athlete.call("GET", "/me/questions").content == b"[]"
    assert scene.state() == "ready"
    scene.admin.person.call("POST", f"{scene.team}/envelopes/ask", ask, 204)
    (question,) = QUESTIONS.validate_json(athlete.call("GET", "/me/questions").content)
    athlete.call("DELETE", f"/me/questions/{question.id}", status=204)
    assert athlete.refused("DELETE", f"/me/questions/{question.id}", status=404) == "not_found"
