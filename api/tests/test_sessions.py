"""Sessions of browsers and phones, and the limits on attempts."""

from sqlalchemy import update

from skadi.auth.models import User
from skadi.auth.schemas import Me
from tests.kit import Town
from tests.people import PHRASE, Json


def test_a_browser_needs_the_csrf_header(town: Town) -> None:
    """A change without it is refused, and reading still works."""
    ana = town.person("Ana")
    ana.csrf = ""
    assert ana.refused("PATCH", "/auth/me", {"alias": "Loba"}) == "csrf"
    assert ana.get("/auth/me", Me).alias == "Ana"


def test_the_cookie_is_closed_to_scripts(town: Town) -> None:
    """Every protective attribute is present."""
    ana = town.person("Ana")
    reply = ana.call("POST", "/auth/login", {"email": ana.email, "password": PHRASE})
    cookie = reply.headers["set-cookie"]
    for part in ("__Host-skadi=", "HttpOnly", "Secure", "SameSite=strict", "Path=/"):
        assert part in cookie


def test_signing_out(town: Town) -> None:
    """The session is gone on the server too."""
    ana = town.person("Ana")
    cookie = ana.http.cookies["__Host-skadi"]
    ana.call("POST", "/auth/logout", status=204)
    ana.http.cookies.set("__Host-skadi", cookie)
    assert ana.refused("GET", "/auth/me", status=401) == "unauthenticated"


def test_an_idle_browser_is_signed_out(town: Town) -> None:
    """Use keeps a session alive for a month, and a week without use ends it."""
    ana = town.person("Ana")
    town.pass_time(days=6)
    ana.get("/auth/me", Me)
    town.pass_time(days=6)
    ana.get("/auth/me", Me)
    town.pass_time(days=8)
    assert ana.refused("GET", "/auth/me", status=401) == "unauthenticated"


def test_a_disabled_account_is_locked_out(town: Town) -> None:
    """Open sessions stop as well."""
    ana = town.person("Ana")
    with town.app.sessions() as db:
        db.execute(update(User).values(disabled_at=town.world.now))
        db.commit()
    assert ana.refused("GET", "/auth/me", status=401) == "unauthenticated"
    login: Json = {"email": ana.email, "password": PHRASE}
    assert ana.refused("POST", "/auth/login", login) == "disabled"
