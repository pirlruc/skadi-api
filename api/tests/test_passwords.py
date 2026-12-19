"""Passwords, mail links, and what they end."""

from tests.kit import Town
from tests.people import PHRASE, Json

NEW = "outra palavra comprida"


def test_links_expire(town: Town) -> None:
    """An old link and an invented one are refused alike."""
    ana = town.person("Ana")
    ana.call("POST", "/auth/password/forgot", {"email": ana.email}, 202)
    token = town.link(ana.email)
    town.pass_time(hours=2)
    for wrong in (token, token[:-1] + "x", "nonsense"):
        body: Json = {"token": wrong, "password": NEW}
        assert ana.refused("POST", "/auth/password/reset", body, 400) == "invalid_link"


def test_a_reset_ends_every_session(town: Town) -> None:
    """The old password and the old browser stop working."""
    ana = town.person("Ana")
    ana.call("POST", "/auth/password/forgot", {"email": ana.email}, 202)
    body: Json = {"token": town.link(ana.email), "password": NEW}
    town.visitor().call("POST", "/auth/password/reset", body, 204)
    assert ana.refused("GET", "/auth/me", status=401) == "unauthenticated"
    ana.sign_in(NEW)


def test_a_reset_for_a_stranger_sends_nothing(town: Town) -> None:
    """The reply is the same, and no mail leaves."""
    town.visitor().call("POST", "/auth/password/forgot", {"email": "x@example.org"}, 202)
    town.work()
    assert not town.world.mails


def test_a_new_password_ends_the_other_sessions(town: Town) -> None:
    """This browser stays signed in, and the current password is needed."""
    ana, tablet = town.person("Ana"), town.visitor()
    tablet.email = ana.email
    tablet.sign_in()
    wrong: Json = {"current": "wrong", "password": NEW}
    assert ana.refused("POST", "/auth/password/change", wrong) == "wrong_password"
    ana.call("POST", "/auth/password/change", {"current": PHRASE, "password": NEW}, 204)
    assert len(ana.call("GET", "/auth/sessions").content) > 0
    assert tablet.refused("GET", "/auth/me", status=401) == "unauthenticated"
