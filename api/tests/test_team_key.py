"""The key of a team and its copies for admins."""

import pytest
from cryptography.exceptions import InvalidTag

from skadi.vault.key_routes import KeyView
from tests import reference as ref
from tests.kit import Town
from tests.people import Json
from tests.vaults import Device


def _device(town: Town, name: str) -> Device:
    """Create a person with a vault."""
    device = Device(town, town.person(name))
    device.save_vault()
    return device


def test_admins_share_one_key(town: Town) -> None:
    """Athletes see only the public half."""
    ana, rui = _device(town, "Ana"), _device(town, "Rui")
    team = town.team(ana.person, rui.person)
    assert rui.person.get(f"{team}/key", KeyView).usable is False
    key = ana.start_key(team)
    seen = rui.person.get(f"{team}/key", KeyView)
    assert (seen.usable, seen.own_wrap, seen.admins) == (True, None, [])
    assert seen.public_key == ref.b64(ref.public_bytes(key))
    wrap = ana.wrap(team, 1, key, rui)
    assert b"not_an_admin" in ana.person.post_json(f"{team}/key/1/wraps", wrap, 422)
    ana.person.call("PUT", f"{team}/members/{rui.person.id}", {"role": "admin"}, 204)
    assert b"no_key" in rui.person.post_json(f"{team}/key/1/wraps", wrap, 403)
    ana.person.post_json(f"{team}/key/1/wraps", wrap, 204)
    assert ref.pkcs8(rui.read_key(team)) == ref.pkcs8(key)
    assert b"key_changed" in ana.person.post_json(f"{team}/key/2/wraps", wrap, 409)


def test_a_copy_opens_only_for_its_admin(town: Town) -> None:
    """The admin is part of the authenticated context."""
    ana, rui = _device(town, "Ana"), _device(town, "Rui")
    team = town.team(ana.person, rui.person)
    ana.person.call("PUT", f"{team}/members/{rui.person.id}", {"role": "admin"}, 204)
    ana.start_key(team, rui)
    rui.key = ana.key
    with pytest.raises(InvalidTag):
        rui.read_key(team)


def test_a_new_version_needs_the_next_number_and_the_own_copy(town: Town) -> None:
    """Two admins cannot both create the same version."""
    ana, rui = _device(town, "Ana"), _device(town, "Rui")
    team = town.team(ana.person, rui.person)
    key = ana.start_key(team)
    body = {"version": 1, "public_key": ref.b64(ref.public_bytes(key))}
    own, other = ana.wrap(team, 1, key, ana), ana.wrap(team, 1, key, rui)
    path = f"{team}/key"
    assert b"key_changed" in ana.person.post_json(path, {**body, "wraps": [own]}, 409)
    body["version"] = 2
    assert b"own_copy_missing" in ana.person.post_json(path, {**body, "wraps": [other]}, 422)


def test_a_former_admin_cannot_read_the_next_envelopes(town: Town) -> None:
    """Losing the role retires the key at once."""
    ana, rui = _device(town, "Ana"), _device(town, "Rui")
    team = town.team(ana.person, rui.person)
    admin: Json = {"role": "admin"}
    ana.person.call("PUT", f"{team}/members/{rui.person.id}", admin, 204)
    ana.start_key(team, rui)
    ana.person.call("PUT", f"{team}/members/{rui.person.id}", {"role": "athlete"}, 204)
    view = ana.person.get(f"{team}/key", KeyView)
    assert (view.usable, view.own_wrap, view.version) == (False, None, 1)
    ana.start_key(team)
    assert ana.person.get(f"{team}/key", KeyView).version == 2
