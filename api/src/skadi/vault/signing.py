"""Sign the audit log. The key is derived from `AUDIT_SECRET`, so there is no key file to keep."""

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


def _key(settings: Settings) -> ec.EllipticCurvePrivateKey:
    """Derive the signing key."""
    secret = settings.audit_secret.get_secret_value().encode()
    raw = HKDF(hashes.SHA256(), 48, b"", b"skadi/audit-key/1").derive(secret)
    return ec.derive_private_key(int.from_bytes(raw) % (_ORDER - 1) + 1, ec.SECP256R1())


def public_key(settings: Settings) -> str:
    """Return the key that clients use to check signatures."""
    point = _key(settings).public_key()
    return b64(
        point.public_bytes(
            serialization.Encoding.X962, serialization.PublicFormat.UncompressedPoint
        )
    )


def sign(settings: Settings, digest: bytes) -> str:
    """Sign a digest. The result is `r ‖ s`, the form Web Crypto uses."""
    der = _key(settings).sign(digest, ec.ECDSA(hashes.SHA256()))
    first, second = utils.decode_dss_signature(der)
    return b64(first.to_bytes(32) + second.to_bytes(32))
