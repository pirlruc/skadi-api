"""When an envelope is deleted."""

from jsonkit import rows
from log import check, read_log
from people import Json
from scene import Scene
from season import join
from skadi.season.views import EnrollmentView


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


def test_dropping_the_race_ends_the_sharing(scene: Scene) -> None:
    """The team no longer goes, so it keeps no envelope and no question."""
    admin = scene.admin.person
    scene.athlete.share(scene.race, scene.mine)
    ask: Json = {**scene.chosen, "fields": ["phone"]}
    admin.call("POST", f"{scene.team}/envelopes/ask", ask, 204)
    admin.call("PUT", scene.race, {"stage": "dropped"})
    assert scene.state() == "missing"
    assert rows(scene.athlete.person.call("GET", "/me/questions")) == []
    assert check(read_log(scene.athlete.person))[-1].action == "revoked"
