"""Fixed inputs of the vectors. Run `python -m tests.vectors` to write the file once."""

import json
from pathlib import Path

from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import ec, utils

from tests import reference as ref

TARGET = Path(__file__).resolve().parents[2] / "protocol" / "vectors" / "v1.json"

ATHLETE = "0b4d6c1e-7a52-4c3f-9a10-000000000001"
ADMIN = "0b4d6c1e-7a52-4c3f-9a10-000000000002"
TEAM = "0b4d6c1e-7a52-4c3f-9a10-000000000003"
RACE = "0b4d6c1e-7a52-4c3f-9a10-000000000004"
DISTANCE = "0b4d6c1e-7a52-4c3f-9a10-000000000005"
ENVELOPE = "0b4d6c1e-7a52-4c3f-9a10-000000000006"
EXPIRES = "2027-03-01T22:00:00Z"
PHRASE = "Trilho da Serra ﬁnal 2027"
PROFILE = {"birth_date": "1990-02-28", "full_name": "Inês D'Ávila Gonçalves", "shirt_size": "S"}
_TEXT = dict[str, str | int]


def _bytes(start: int, length: int) -> bytes:
    """Return a recognizable byte pattern in place of random bytes."""
    return bytes((start + step) % 256 for step in range(length))


def _vault() -> _TEXT:
    """Wrap a vault key with a passphrase and with a passkey, and encrypt a vault."""
    salt, key, nonce = _bytes(1, 16), _bytes(32, 32), _bytes(96, 12)
    prf = _bytes(64, 32)
    wrapping = ref.wrapping_key(PHRASE, salt)
    passkey = ref.hkdf(prf, b"", b"skadi/passkey/1")
    by_phrase = ref.context("skadi/vault-key/1", ATHLETE, "passphrase")
    by_passkey = ref.context("skadi/vault-key/1", ATHLETE, "passkey")
    content = ref.canonical({"profile": PROFILE})
    return {
        "passphrase": PHRASE,
        "salt": ref.b64(salt),
        "wrapping_key": ref.b64(wrapping),
        "vault_key": ref.b64(key),
        "iv": ref.b64(nonce),
        "wrapped_key": ref.b64(ref.encrypt(wrapping, nonce, key, by_phrase)),
        "prf_output": ref.b64(prf),
        "passkey_wrapped_key": ref.b64(ref.encrypt(passkey, nonce, key, by_passkey)),
        "revision": 7,
        "content": content.decode(),
        "ciphertext": ref.b64(
            ref.encrypt(key, nonce, content, ref.context("skadi/vault/1", ATHLETE, 7))
        ),
    }


def _sealed(message: ref.Sealed) -> _TEXT:
    """Write a sealed message as its document."""
    return {
        "version": 1,
        "ephemeral_key": ref.b64(message.ephemeral_key),
        "iv": ref.b64(message.nonce),
        "ciphertext": ref.b64(message.ciphertext),
    }


def envelope_context(**changes: str | int) -> bytes:
    """Return the context of the example envelope, with optional wrong values."""
    values: _TEXT = {
        "team": TEAM,
        "version": 2,
        "race": RACE,
        "distance": DISTANCE,
        "athlete": ATHLETE,
        "envelope": ENVELOPE,
        "fields": "birth_date,full_name,shirt_size",
        "expires": EXPIRES,
    }
    return ref.context("skadi/envelope/1", *(values | changes).values())


def team_key() -> ec.EllipticCurvePrivateKey:
    """Return the private key of the example team."""
    return ref.private_key(0x5EED0002)


def _ephemeral() -> ec.EllipticCurvePrivateKey:
    """Return the key that a client would create for one message."""
    return ref.private_key(0x5EED0003)


def sealed_envelope() -> ref.Sealed:
    """Seal the example profile to the example team."""
    public = ref.public_bytes(team_key())
    nonce = _bytes(160, 12)
    return ref.seal(public, ref.padded(PROFILE), envelope_context(), _ephemeral(), nonce)


def _audit() -> dict[str, str | int]:
    """Chain and sign one entry."""
    entry = ref.canonical(
        {
            "sequence": 1,
            "at": "2027-02-01T10:00:00Z",
            "athlete_id": ATHLETE,
            "team_id": TEAM,
            "actor_id": ADMIN,
            "action": "opened",
            "race_id": RACE,
            "envelope_id": ENVELOPE,
            "fields": ["birth_date", "full_name", "shirt_size"],
        }
    )
    digest = ref.audit_hash("0" * 64, entry)
    signer = ref.private_key(0x5EED0004)
    der = signer.sign(bytes.fromhex(digest), ec.ECDSA(hashes.SHA256()))
    first, second = utils.decode_dss_signature(der)
    return {
        "previous": "0" * 64,
        "entry": entry.decode(),
        "hash": digest,
        "public_key": ref.b64(ref.public_bytes(signer)),
        "signature": ref.b64(first.to_bytes(32) + second.to_bytes(32)),
    }


def build() -> dict[str, dict[str, str | int | _TEXT]]:
    """Compute every vector."""
    admin, team = ref.private_key(0x5EED0001), team_key()
    own, nonce = _ephemeral(), _bytes(160, 12)
    key_context = ref.context("skadi/team-key/1", TEAM, 2, ADMIN)
    public = ref.public_bytes(team)
    plaintext = ref.padded(PROFILE)
    return {
        "ids": {
            "athlete": ATHLETE,
            "admin": ADMIN,
            "team": TEAM,
            "race": RACE,
            "distance": DISTANCE,
            "envelope": ENVELOPE,
        },
        "vault": {**_vault()},
        "team_key": {
            "version": 2,
            "admin_private_key": ref.b64(ref.pkcs8(admin)),
            "admin_public_key": ref.b64(ref.public_bytes(admin)),
            "private_key": ref.b64(ref.pkcs8(team)),
            "public_key": ref.b64(public),
            "fingerprint": ref.fingerprint(TEAM, public),
            "ephemeral_private_key": ref.b64(ref.pkcs8(own)),
            "context": key_context.decode(),
            "sealed": _sealed(
                ref.seal(ref.public_bytes(admin), ref.pkcs8(team), key_context, own, nonce)
            ),
        },
        "envelope": {
            "expires_at": EXPIRES,
            "context": envelope_context().decode(),
            "plaintext": plaintext.decode(),
            "ephemeral_private_key": ref.b64(ref.pkcs8(own)),
            "sealed": _sealed(sealed_envelope()),
        },
        "profile": {
            "salt": ref.b64(_bytes(200, 32)),
            "canonical": ref.canonical(PROFILE).decode(),
            "checksum": ref.b64(ref.checksum(_bytes(200, 32), PROFILE)),
        },
        "audit": {**_audit()},
    }


if __name__ == "__main__":
    TARGET.write_text(json.dumps(build(), indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
