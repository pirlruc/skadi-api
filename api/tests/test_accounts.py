"""Accounts: registration, mail links, passwords, and deletion."""

from skadi.auth.schemas import Me
from tests.kit import Town
from tests.people import PHRASE, Json
from tests.test_passwords import NEW


def _registration(email: str, alias: str = "Ana") -> Json:
    """Return the body of a registration."""
    return {"email": email, "alias": alias, "password": PHRASE}


def test_an_account_works_after_its_address_is_proved(town: Town) -> None:
    """Before that, the right password sends a new link."""
    ana = town.visitor()
    ana.email = "ana@example.org"
    ana.call("POST", "/auth/register", _registration(ana.email), 202)
    first = town.link(ana.email)
    login: Json = {"email": ana.email, "password": PHRASE}
    assert ana.refused("POST", "/auth/login", login) == "email_not_verified"
    second = town.link(ana.email)
    assert first != second
    assert ana.refused("POST", "/auth/verify", {"token": first}, 400) == "invalid_link"
    ana.call("POST", "/auth/verify", {"token": second}, 204)
    assert ana.refused("POST", "/auth/verify", {"token": second}, 400) == "invalid_link"
    ana.sign_in()
    assert ana.get("/auth/me", Me).alias == "Ana"


def test_registration_does_not_tell_who_has_an_account(town: Town) -> None:
    """Both replies are equal. The owner of the address gets a mail."""
    town.person("Ana")
    visitor = town.visitor()
    known = visitor.call("POST", "/auth/register", _registration("ANA@example.org"), 202)
    unknown = visitor.call("POST", "/auth/register", _registration("rui@example.org"), 202)
    assert known.content == unknown.content
    town.work()
    assert [mail.subject for mail in town.world.mails[-2:]] == [
        "Já tens uma conta na Skadi",
        "Confirma o teu endereço",
    ]


def test_a_second_registration_keeps_the_first_password(town: Town) -> None:
    """Whoever does not own the address cannot choose its password."""
    ana = town.visitor()
    ana.email = "ana@example.org"
    ana.call("POST", "/auth/register", _registration(ana.email), 202)
    other = _registration(ana.email) | {"password": NEW}
    ana.call("POST", "/auth/register", other, 202)
    ana.call("POST", "/auth/verify", {"token": town.link(ana.email)}, 204)
    login: Json = {"email": ana.email, "password": NEW}
    assert ana.refused("POST", "/auth/login", login, 401) == "invalid_credentials"
    ana.sign_in()


def test_registration_can_be_closed(town: Town) -> None:
    """Then only invited people get an account."""
    town.app.settings.registration_open = False
    try:
        body = _registration("ana@example.org")
        code = town.visitor().refused("POST", "/auth/register", body)
    finally:
        town.app.settings.registration_open = True
    assert code == "registration_closed"
