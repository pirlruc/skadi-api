"""Tokens of a phone."""

from skadi.auth.schemas import Me, Tokens
from tests.kit import Town
from tests.people import Json, Person, phone_tokens


def _bearer(person: Person, token: str) -> None:
    """Send a token with every request, like a phone."""
    person.http.headers["authorization"] = f"Bearer {token}"


def test_a_phone_uses_and_renews_tokens(town: Town) -> None:
    """No cookie and no CSRF header. The short token ends after 15 minutes."""
    ana = town.person("Ana")
    phone = town.visitor()
    phone.email = ana.email
    tokens = phone_tokens(phone)
    _bearer(phone, tokens.access_token)
    assert phone.send("PATCH", "/auth/me", {"alias": "Loba"}, Me).alias == "Loba"
    town.pass_time(minutes=16)
    assert phone.refused("GET", "/auth/me", status=401) == "unauthenticated"
    body: Json = {"refresh_token": tokens.refresh_token}
    _bearer(phone, phone.send("POST", "/auth/refresh", body, Tokens).access_token)
    phone.get("/auth/me", Me)


def test_a_stolen_refresh_token_ends_the_session(town: Town) -> None:
    """The second use of a token shows that two people have it."""
    ana = town.person("Ana")
    tokens = phone_tokens(ana)
    body: Json = {"refresh_token": tokens.refresh_token}
    renewed = ana.send("POST", "/auth/refresh", body, Tokens)
    assert ana.refused("POST", "/auth/refresh", body, 401) == "unauthenticated"
    thief: Json = {"refresh_token": renewed.refresh_token}
    assert ana.refused("POST", "/auth/refresh", thief, 401) == "unauthenticated"
    ana.http.cookies.clear()
    _bearer(ana, renewed.access_token)
    assert ana.refused("GET", "/auth/me", status=401) == "unauthenticated"
