"""When an envelope is deleted."""

from skadi.season.views import EnrollmentView
from tests.people import Json
from tests.scene import Scene
from tests.season import join


def test_an_athlete_revokes(scene: Scene) -> None:
    """The envelope is gone at once, and nobody else can delete it."""
    admin, athlete = scene.admin.person, scene.athlete.person
    ident = scene.athlete.share(scene.race, scene.mine)
    assert admin.refused("DELETE", f"/me/envelopes/{ident}", status=404) == "not_found"
    athlete.call("DELETE", f"/me/envelopes/{ident}", status=204)
    assert scene.state() == "missing"


def test_an_expired_envelope_is_closed_before_it_is_deleted(scene: Scene) -> None:
    """The worker can be late."""
    scene.athlete.share(scene.race, scene.mine, hours=2)
    scene.town.pass_time(hours=3)
    path = f"{scene.team}/envelopes/open"
    assert scene.admin.person.call("POST", path, scene.chosen).content == b"[]"
    scene.town.work()
    assert scene.state() == "missing"


def test_an_envelope_is_for_one_distance_and_until_enrolled(scene: Scene) -> None:
    """After that the team does not need the data."""
    admin, athlete = scene.admin.person, scene.athlete.person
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
