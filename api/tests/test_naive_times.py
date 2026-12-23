"""A time without a zone is refused with 422, never a server error."""

from tests.custom import custom
from tests.people import Json
from tests.scene import Scene

NAIVE = "2027-02-01T10:00:00"


def test_terms_refuse_a_deadline_without_a_zone(scene: Scene) -> None:
    """The deadline is compared with the day of the race."""
    scene.admin.person.call("PUT", scene.race, {"deadline": NAIVE}, 422)


def test_an_envelope_refuses_an_expiry_without_a_zone(scene: Scene) -> None:
    """The expiry is bound into the ciphertext, so the zone has to be there."""
    body = {**scene.athlete.envelope(scene.race, scene.mine), "expires_at": NAIVE}
    scene.athlete.person.post_json("/me/envelopes", body, 422)


def test_notices_refuse_a_moment_without_a_zone(scene: Scene) -> None:
    """Reading up to a moment needs the zone."""
    scene.athlete.person.call("POST", "/me/notices/read", {"until": NAIVE}, 422)


def test_a_custom_race_refuses_times_without_a_zone(scene: Scene) -> None:
    """Both the phases and the start of a distance."""
    phase: Json = {
        "phase_name": "Única",
        "opens_at": NAIVE,
        "closes_at": "2027-05-01T00:00:00Z",
        "price_eur": "7.50",
    }
    distance: Json = {"name": "Corrida", "distance_km": "10", "start_datetime": NAIVE}
    admin = scene.admin.person
    admin.call("POST", f"{scene.team}/races", custom(phases=[phase]), 422)
    admin.call("POST", f"{scene.team}/races", custom(distances=[distance]), 422)
