"""Mail settings and push."""

import base64

import pytest
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import ec, utils
from pydantic import BaseModel

import reference as ref
from kit import Town
from season import choose
from skadi.notices.push import http_push, is_push_service
from skadi.notices.settings_routes import ChannelsView


class _Claims(BaseModel):
    """Who a push is for."""

    aud: str


ADDRESS = "https://fcm.googleapis.com/fcm/send/abc"


def test_mail_can_be_switched_off(town: Town) -> None:
    """The notice still waits in the app."""
    ana, rui = town.person("Ana"), town.person("Rui")
    team = town.team(ana, rui)
    assert rui.send("PUT", "/me/notices/settings", {"mail": False}, ChannelsView).mail is False
    sent = len(town.world.mails)
    choose(town, ana, team)
    town.work()
    assert len(town.world.mails) == sent


def test_a_push_proves_who_sent_it(town: Town) -> None:
    """The token names the push service and is signed with the key that the browser knows."""
    ana, rui = town.person("Ana"), town.person("Rui")
    team = town.team(ana, rui)
    rui.call("POST", "/me/notices/browsers", {"address": ADDRESS}, 204)
    choose(town, ana, team)
    town.work()
    ((address, header),) = town.world.pushes
    assert address == ADDRESS
    token, _, key = header.removeprefix("vapid t=").partition(", k=")
    assert rui.get("/me/notices/settings", ChannelsView).push_key == key
    signed, _, signature = token.rpartition(".")
    claims = _Claims.model_validate_json(ref.unb64(signed.partition(".")[2]))
    assert claims.aud == "https://fcm.googleapis.com"
    raw = base64.urlsafe_b64decode(signature + "==")
    der = utils.encode_dss_signature(int.from_bytes(raw[:32]), int.from_bytes(raw[32:]))
    public = ec.EllipticCurvePublicKey.from_encoded_point(ec.SECP256R1(), ref.unb64(key))
    public.verify(der, signed.encode(), ec.ECDSA(hashes.SHA256()))


def test_a_browser_that_is_gone_is_forgotten(town: Town) -> None:
    """The push service says so. A person can also ask for it."""
    ana, rui = town.person("Ana"), town.person("Rui")
    team = town.team(ana, rui)
    rui.call("POST", "/me/notices/browsers", {"address": ADDRESS}, 204)
    town.world.push_status = 410
    choose(town, ana, team)
    town.work()
    assert rui.get("/me/notices/settings", ChannelsView).browsers == 0
    ana.call("POST", "/me/notices/browsers", {"address": ADDRESS}, 204)
    rui.call("POST", "/me/notices/browsers/forget", {"address": ADDRESS}, 204)
    assert ana.get("/me/notices/settings", ChannelsView).browsers == 1
    ana.call("POST", "/me/notices/browsers/forget", {"address": ADDRESS}, 204)
    assert ana.get("/me/notices/settings", ChannelsView).browsers == 0


@pytest.mark.parametrize(
    ("address", "known"),
    [
        (ADDRESS, True),
        ("https://web.push.apple.com/x", True),
        ("http://fcm.googleapis.com/x", False),
        ("https://fcm.googleapis.com:8443/x", False),
        ("https://fcm.googleapis.com:x/", False),
        ("https://user@fcm.googleapis.com/x", False),
        ("https://fcm.googleapis.com.example.org/x", False),
        ("https://push.apple.com.example.org/x", False),
        ("https://127.0.0.1/x", False),
    ],
)
def test_only_push_services_are_called(address: str, known: bool) -> None:
    """Otherwise a person could make the server call any address."""
    assert is_push_service(address) is known


def test_an_unknown_service_is_refused(town: Town) -> None:
    """The route applies the same check."""
    body = {"address": "https://example.org/push"}
    ana = town.person("Ana")
    assert b"unknown_push_service" in ana.post_json("/me/notices/browsers", body, 422)


def test_the_real_client_sends_an_empty_body(address: str) -> None:
    """The test server answers 501, because it has no POST."""
    send = http_push(resolve=lambda _host: ["127.0.0.1"], public_only=False)
    assert send(address, "vapid t=x, k=y") == 501
