"""Password hashes of accounts. The vault passphrase never reaches this service."""

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError

from skadi.auth.hash_pool import MEMORY_KIB, POOL

# The parameters are written out, so a new release of the library cannot change them.
_HASHER = PasswordHasher(time_cost=3, memory_cost=MEMORY_KIB, parallelism=4)
# Checked when an account does not exist, so both cases take the same time.
NOBODY = _HASHER.hash("nobody")


def hash_password(password: str) -> str:
    """Hash a password with Argon2id."""
    POOL.hold()
    try:
        return _HASHER.hash(password)
    finally:
        POOL.release()


def password_matches(stored: str | None, password: str) -> bool:
    """Compare a password with a stored hash, which may be missing."""
    POOL.hold()
    try:
        _HASHER.verify(stored or NOBODY, password)
    except (VerificationError, InvalidHashError):
        return False
    finally:
        POOL.release()
    return stored is not None
