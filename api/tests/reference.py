"""Reference implementation of `protocol/README.md`, versions 1 and 1.1.

It lives with the tests on purpose. The service must not contain code that decrypts.
"""

import base64
import hashlib
import hmac
import json
import unicodedata
from dataclasses import dataclass
from datetime import datetime

from argon2.low_level import Type, hash_secret_raw
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec, utils
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.hkdf import HKDF

PADDING = 1024


def b64(raw: bytes) -> str:
    """Encode as base64url without padding."""
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode()


def unb64(text: str) -> bytes:
    """Decode base64url without padding."""
    return base64.urlsafe_b64decode(text + "=" * (-len(text) % 4))


def context(*lines: str | int) -> bytes:
    """Join the authenticated values of one message."""
    return "\n".join(str(line) for line in lines).encode()


def canonical(value: object) -> bytes:
    """Write canonical JSON."""
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()


def wrapping_key(passphrase: str, salt: bytes) -> bytes:
    """Derive the key that wraps the vault key."""
    secret = unicodedata.normalize("NFKC", passphrase).encode()
    return hash_secret_raw(secret, salt, 3, 65536, 1, 32, Type.ID)


def hkdf(secret: bytes, salt: bytes, info: bytes) -> bytes:
    """Derive a 32-byte key."""
    return HKDF(hashes.SHA256(), 32, salt, info).derive(secret)


def encrypt(key: bytes, nonce: bytes, plaintext: bytes, bound: bytes) -> bytes:
    """Encrypt with AES-256-GCM."""
    return AESGCM(key).encrypt(nonce, plaintext, bound)


def decrypt(key: bytes, nonce: bytes, ciphertext: bytes, bound: bytes) -> bytes:
    """Decrypt with AES-256-GCM. A changed context raises `InvalidTag`."""
    return AESGCM(key).decrypt(nonce, ciphertext, bound)


def private_key(scalar: int) -> ec.EllipticCurvePrivateKey:
    """Build the private key of a known scalar."""
    return ec.derive_private_key(scalar, ec.SECP256R1())


def public_bytes(key: ec.EllipticCurvePrivateKey) -> bytes:
    """Return the public key as an uncompressed point."""
    return key.public_key().public_bytes(
        serialization.Encoding.X962, serialization.PublicFormat.UncompressedPoint
    )


def pkcs8(key: ec.EllipticCurvePrivateKey) -> bytes:
    """Return the private key as PKCS #8."""
    return key.private_bytes(
        serialization.Encoding.DER,
        serialization.PrivateFormat.PKCS8,
        serialization.NoEncryption(),
    )


@dataclass(frozen=True)
class Sealed:
    """A message sealed to a public key."""

    ephemeral_key: bytes
    nonce: bytes
    ciphertext: bytes


def _shared(own: ec.EllipticCurvePrivateKey, other: bytes) -> bytes:
    """Run ECDH with a public key that arrived as bytes."""
    return own.exchange(
        ec.ECDH(), ec.EllipticCurvePublicKey.from_encoded_point(ec.SECP256R1(), other)
    )


def seal(
    receiver: bytes, plaintext: bytes, bound: bytes, own: ec.EllipticCurvePrivateKey, nonce: bytes
) -> Sealed:
    """Seal a message. Outside of vectors, `own` and `nonce` are random and used once."""
    ephemeral = public_bytes(own)
    key = hkdf(_shared(own, receiver), ephemeral + receiver, bound)
    return Sealed(ephemeral, nonce, encrypt(key, nonce, plaintext, bound))


def unseal(receiver: ec.EllipticCurvePrivateKey, message: Sealed, bound: bytes) -> bytes:
    """Open a sealed message."""
    salt = message.ephemeral_key + public_bytes(receiver)
    key = hkdf(_shared(receiver, message.ephemeral_key), salt, bound)
    return decrypt(key, message.nonce, message.ciphertext, bound)


def padded(fields: dict[str, str]) -> bytes:
    """Write the plaintext of an envelope."""
    text = canonical({"fields": fields})
    return text + b" " * (-len(text) % PADDING)


def fingerprint(team_id: str, public: bytes) -> str:
    """Return the text people compare."""
    digest = hashlib.sha256(context("skadi/team-public/1", team_id, "") + public).digest()
    text = base64.b32encode(digest[:10]).decode()
    return " ".join(text[start : start + 4] for start in range(0, 16, 4))


def checksum(salt: bytes, profile: dict[str, str]) -> bytes:
    """Return the salted checksum of a profile."""
    body = context("skadi/profile/1", "") + canonical(profile)
    return hmac.new(salt, body, hashlib.sha256).digest()


def audit_hash(previous: str, entry: bytes) -> str:
    """Return the hash of one audit entry."""
    return hashlib.sha256(context("skadi/audit/1", previous, "") + entry).hexdigest()


def user_fingerprint(user_id: str, public: bytes) -> str:
    """Return the text two people compare to trust the key of a user (protocol 1.1, 7.1)."""
    digest = hashlib.sha256(context("skadi/user-public/1", user_id, "") + public).digest()
    text = base64.b32encode(digest[:10]).decode()
    return " ".join(text[start : start + 4] for start in range(0, 16, 4))


def holds(private: ec.EllipticCurvePrivateKey, listed: bytes) -> bool:
    """Tell whether an opened private key belongs to the listed public key (protocol 1.1, 7.2).

    The public key that PKCS #8 may carry is never read. The point is derived from the scalar,
    compared with the listed key, and then checked with a fresh pair: both sides of the key
    agreement have to give the same secret.
    """
    if public_bytes(private) != listed:
        return False
    fresh = private_key(0x5EED0003)
    try:
        return _shared(private, public_bytes(fresh)) == _shared(fresh, listed)
    except ValueError:
        return False


def rollback_replaces(backup: int, server: int, stored: int) -> bool:
    """Tell whether a backup of the server may replace the local copy (protocol 1.1, 7.6)."""
    return backup == server and backup > stored


def wrong_address(
    envelope: dict[str, str | int], asked: dict[str, str | int], seen: set[str]
) -> str:
    """Return the first reason to refuse an envelope, or an empty text (protocol 1.1, 7.7).

    Args:
        envelope: Fields `id`, `team_id`, `team_key_version`, `race_id`, `distance_id`,
            `athlete_id`, and `expires_at`.
        asked: The same fields, as the client asked for them, and `now`.
        seen: Identifiers of the envelopes already accepted in this answer.

    Returns:
        The name of the field that does not match, `expired`, `duplicate`, or an empty text.
    """
    for name in ("team_id", "team_key_version", "race_id", "athlete_id", "distance_id"):
        if envelope[name] != asked[name]:
            return name
    expires = datetime.fromisoformat(str(envelope["expires_at"]))
    if expires <= datetime.fromisoformat(str(asked["now"])):
        return "expired"
    return "duplicate" if envelope["id"] in seen else ""


def endorse(old: ec.EllipticCurvePrivateKey, from_sequence: int, new_public: bytes) -> bytes:
    """Sign the handover of the audit key to a new one (protocol 1.1, 7.8), as `r ‖ s`."""
    message = context("skadi/audit-key-change/1", from_sequence, b64(new_public))
    first, second = utils.decode_dss_signature(old.sign(message, ec.ECDSA(hashes.SHA256())))
    return first.to_bytes(32) + second.to_bytes(32)


def endorsed(old: bytes, from_sequence: int, new_public: bytes, signature: bytes) -> bool:
    """Check the signature of `endorse` with the public key of the old audit key."""
    message = context("skadi/audit-key-change/1", from_sequence, b64(new_public))
    der = utils.encode_dss_signature(int.from_bytes(signature[:32]), int.from_bytes(signature[32:]))
    key = ec.EllipticCurvePublicKey.from_encoded_point(ec.SECP256R1(), old)
    try:
        key.verify(der, message, ec.ECDSA(hashes.SHA256()))
    except InvalidSignature:
        return False
    return True
