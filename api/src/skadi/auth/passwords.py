"""Password hashes of accounts. The vault passphrase never reaches this service."""

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError

_HASHER = PasswordHasher()
# Checked when an account does not exist, so both cases take the same time.
_NOBODY = _HASHER.hash("nobody")


def hash_password(password: str) -> str:
    """Hash a password with Argon2id."""
    return _HASHER.hash(password)


def password_matches(stored: str | None, password: str) -> bool:
    """Compare a password with a stored hash, which may be missing."""
    try:
        _HASHER.verify(stored or _NOBODY, password)
    except (VerificationError, InvalidHashError):
        return False
    return stored is not None
