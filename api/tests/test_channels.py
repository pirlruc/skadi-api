"""Mail settings and push."""

import base64

from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import ec, utils
from pydantic import BaseModel

import reference as ref
from kit import Town
from season import choose
from skadi.notices.settings_routes import ChannelsView

ADDRESS = "https://fcm.googleapis.com/fcm/send/abc"


class _Claims(BaseModel):
    """Who a push is for."""

    aud: str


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
