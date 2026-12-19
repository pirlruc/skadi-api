"""Athletes share, admins read, and the server deletes."""

from skadi.season.views import EnrollmentView
from tests import reference as ref
from tests.people import Json
from tests.scene import Scene
from tests.season import join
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


def test_the_envelope_goes_when_it_is_not_needed(scene: Scene) -> None:
    """Enrolled, revoked, expired, or another distance."""
    admin, athlete = scene.admin.person, scene.athlete.person
    ident = scene.athlete.share(scene.race, scene.mine)
    assert admin.refused("DELETE", f"/me/envelopes/{ident}", status=404) == "not_found"
    athlete.call("DELETE", f"/me/envelopes/{ident}", status=204)
    assert scene.state() == "missing"
    scene.athlete.share(scene.race, scene.mine, hours=2)
    scene.town.pass_time(hours=3)
    path = f"{scene.team}/envelopes/open"
    assert admin.call("POST", path, scene.chosen).content == b"[]"
    scene.town.work()
    assert scene.state() == "missing"
    scene.athlete.share(scene.race, scene.mine)
    mine = join(athlete, scene.race, distance=1)
    assert mine.data == "missing"
    scene.athlete.share(scene.race, mine)
    for status in ("approved", "enrolled"):
        change: Json = {"status": status}
        admin.send("PATCH", f"{scene.team}/enrollments/{mine.id}", change, EnrollmentView)
    assert scene.state() == "missing"
    ask: Json = {**scene.chosen, "fields": ["phone"]}
    assert admin.refused("POST", f"{scene.team}/envelopes/ask", ask, 409) == "not_needed"
    late = scene.athlete.envelope(scene.race, mine)
    assert b"not_needed" in athlete.post_json("/me/envelopes", late, 409)
