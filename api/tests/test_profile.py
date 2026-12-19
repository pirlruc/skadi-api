"""The signed-in account: alias, sessions, and deletion."""

from skadi.auth.schemas import Me, SessionView
from tests.kit import Town
from tests.people import PHRASE, Json


def test_sessions_are_listed_and_closed(town: Town) -> None:
    """People end their own sessions, and nobody else's."""
    ana, rui = town.person("Ana"), town.person("Rui")
    own = SessionView.model_validate_json(ana.call("GET", "/auth/sessions").content[1:-1])
    assert own.current and own.device == "Navegador"
    assert rui.refused("DELETE", f"/auth/sessions/{own.id}", status=404) == "not_found"
    ana.call("DELETE", f"/auth/sessions/{own.id}", status=204)
    assert ana.refused("GET", "/auth/me", status=401) == "unauthenticated"


def test_alias_changes(town: Town) -> None:
    """A line break is refused, because the alias ends up in files and mails."""
    ana = town.person("Ana")
    assert ana.send("PATCH", "/auth/me", {"alias": "Loba"}, Me).alias == "Loba"
    assert ana.refused("PATCH", "/auth/me", {"alias": "a\nb"}, 422) == "invalid_request"


def test_deleting_an_account(town: Town) -> None:
    """It needs the password, and a team must keep an admin."""
    ana, rui = town.person("Ana"), town.person("Rui")
    team = town.team(ana, rui)
    assert ana.refused("POST", "/auth/me/delete", {"password": "wrong"}) == "wrong_password"
    body: Json = {"password": PHRASE}
    assert ana.refused("POST", "/auth/me/delete", body, 409) == "last_admin"
    rui.call("POST", "/auth/me/delete", body, 204)
    ana.call("POST", "/auth/me/delete", body, 204)
    assert ana.refused("GET", team, status=401) == "unauthenticated"
