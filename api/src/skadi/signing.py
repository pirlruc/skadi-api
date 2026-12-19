"""Signing keys. They are derived from `AUDIT_SECRET`, so there is no key file to keep."""

import base64

from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec, utils
from cryptography.hazmat.primitives.kdf.hkdf import HKDF

from skadi.settings import Settings

# Order of P-256. 48 derived bytes make the remainder uniform enough (FIPS 186-5, A.2.1).
_ORDER = 0xFFFFFFFF00000000FFFFFFFFFFFFFFFFBCE6FAADA7179E84F3B9CAC2FC632551


def b64(raw: bytes) -> str:
    """Encode as base64url without padding."""
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode()


def derive(settings: Settings, label: str) -> ec.EllipticCurvePrivateKey:
    """Derive the key for one use. Two labels give unrelated keys."""
    secret = settings.audit_secret.get_secret_value().encode()
    raw = HKDF(hashes.SHA256(), 48, b"", label.encode()).derive(secret)
    return ec.derive_private_key(int.from_bytes(raw) % (_ORDER - 1) + 1, ec.SECP256R1())


def point(key: ec.EllipticCurvePrivateKey) -> bytes:
    """Return the public half as an uncompressed point."""
    encoding, form = serialization.Encoding.X962, serialization.PublicFormat.UncompressedPoint
    return key.public_key().public_bytes(encoding, form)


def sign(key: ec.EllipticCurvePrivateKey, message: bytes) -> bytes:
    """Sign with ECDSA and SHA-256. The result is `r ‖ s`, the form browsers use."""
    first, second = utils.decode_dss_signature(key.sign(message, ec.ECDSA(hashes.SHA256())))
    return first.to_bytes(32) + second.to_bytes(32)
