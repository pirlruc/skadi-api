"""Envelopes that the server does not accept."""

from skadi.season.views import SeasonRace
from tests.scene import Scene


def test_a_wrong_envelope_is_refused(scene: Scene) -> None:
    """The server checks everything that it can see."""
    athlete, good = scene.athlete.person, scene.athlete.envelope(scene.race, scene.mine)
    stranger = scene.town.person("Eva")
    assert b"not_found" in stranger.post_json("/me/envelopes", good, 404)
    wrong = {**good, "athlete_id": str(stranger.id)}
    assert b"not_found" in athlete.post_json("/me/envelopes", wrong, 404)
    wrong = {**good, "distance_id": str(stranger.id)}
    assert b"other_distance" in athlete.post_json("/me/envelopes", wrong, 409)
    wrong = {**good, "team_key_version": 2}
    assert b"key_changed" in athlete.post_json("/me/envelopes", wrong, 409)
    for hours in (-1, 23 * 24 + 1):
        wrong = scene.athlete.envelope(scene.race, scene.mine, hours)
        assert b"invalid_expiry" in athlete.post_json("/me/envelopes", wrong, 422)
    athlete.post_json("/me/envelopes", good, 201)
    assert b"already_shared" in athlete.post_json("/me/envelopes", good, 409)


def test_without_a_deadline_three_days_are_the_limit(scene: Scene) -> None:
    """A later date would keep data for no reason."""
    scene.admin.person.send("PUT", scene.race, {}, SeasonRace)
    long = scene.athlete.envelope(scene.race, scene.mine, 73)
    assert b"invalid_expiry" in scene.athlete.person.post_json("/me/envelopes", long, 422)
    scene.athlete.share(scene.race, scene.mine, 72)
