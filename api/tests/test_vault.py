"""The own vault: public key, completeness, and backup."""

from skadi.vault.key_routes import KeyView
from skadi.vault.own_routes import VaultView
from tests import reference as ref
from tests.kit import Town
from tests.vaults import Device, new_key


def _backup(user_id: str, revision: int) -> dict[str, object]:
    """Build an encrypted vault. Its content does not matter here."""
    return {
        "format": "skadi/vault",
        "version": 1,
        "user_id": user_id,
        "revision": revision,
        "kdf": {
            "name": "argon2id",
            "memory_kib": 65536,
            "passes": 3,
            "lanes": 1,
            "salt": ref.b64(bytes(16)),
        },
        "wraps": [
            {"method": "passphrase", "iv": ref.b64(bytes(12)), "ciphertext": ref.b64(bytes(48))}
        ],
        "iv": ref.b64(bytes(12)),
        "ciphertext": "AAAA",
    }


def test_devices_do_not_overwrite_each_other(town: Town) -> None:
    """A device with an old copy has to read first."""
    ana = town.person("Ana")
    assert ana.call("GET", "/me/vault").content == b"null"
    device, old = Device(town, ana), Device(town, ana)
    assert device.save_vault().filled_fields == ["full_name", "tax_number"]
    old.key = device.key
    body = {
        "based_on": 0,
        "revision": 1,
        "public_key": ref.b64(ref.public_bytes(old.key)),
        "checksum": ref.b64(bytes(32)),
        "filled_fields": [],
    }
    assert b"vault_changed" in ana.put_json("/me/vault", body, 409)
    assert device.save_vault().revision == 2


def test_a_backup_belongs_to_one_account_and_revision(town: Town) -> None:
    """It comes back exactly, and it can be forgotten."""
    ana = town.person("Ana")
    body = {
        "based_on": 0,
        "revision": 1,
        "public_key": ref.b64(ref.public_bytes(new_key())),
        "checksum": ref.b64(bytes(32)),
        "filled_fields": [],
        "backup": _backup(str(ana.id), 2),
    }
    assert b"invalid_vault" in ana.put_json("/me/vault", body, 422)
    body["backup"] = _backup(str(town.person("Rui").id), 1)
    assert b"invalid_vault" in ana.put_json("/me/vault", body, 422)
    body["backup"] = _backup(str(ana.id), 1)
    stored = VaultView.model_validate_json(ana.put_json("/me/vault", body, 200)).backup
    assert stored is not None
    assert stored.model_dump(mode="json", exclude_none=True) == body["backup"]
    ana.call("DELETE", "/me/vault", status=204)
    assert ana.call("GET", "/me/vault").content == b"null"


def test_a_new_vault_loses_the_old_copies_of_team_keys(town: Town) -> None:
    """They were sealed to a key that is gone."""
    ana = town.person("Ana")
    team = town.team(ana)
    device = Device(town, ana)
    device.save_vault()
    device.start_key(team)
    device.key = new_key()
    device.save_vault()
    view = ana.get(f"{team}/key", KeyView)
    assert view.own_wrap is None
    assert [admin.has_key for admin in view.admins] == [False]
