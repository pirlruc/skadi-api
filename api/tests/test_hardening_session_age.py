"""Limits that a stranger can reach: body size, mail login, push targets, and session age."""

from kit import Town
from people import Json, phone_tokens
from skadi.auth.schemas import Tokens


def test_a_phone_cannot_renew_a_session_for_ever(town: Town) -> None:
    """After 180 days the person signs in again."""
    ana = town.person("Ana")
    tokens = phone_tokens(ana)
    for _ in range(5):
        town.pass_time(days=35)
        body: Json = {"refresh_token": tokens.refresh_token}
        tokens = ana.send("POST", "/auth/refresh", body, Tokens)
    town.pass_time(days=10)
    body = {"refresh_token": tokens.refresh_token}
    assert ana.refused("POST", "/auth/refresh", body, 401) == "unauthenticated"
