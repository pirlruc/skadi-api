"""Reference implementation of `protocol/README.md`, version 1.

It lives with the tests on purpose. The service must not contain code that decrypts.
"""

import base64
import hashlib
import hmac
import json
import unicodedata
from dataclasses import dataclass

from argon2.low_level import Type, hash_secret_raw
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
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
