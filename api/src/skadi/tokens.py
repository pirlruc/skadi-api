"""Random tokens, and keyed digests of everything the server must recognize again."""

import hashlib
import hmac
import secrets
from uuid import UUID

from skadi.settings import Settings


def new_token() -> str:
    """Return 256 random bits."""
    return secrets.token_urlsafe(32)


def digest(settings: Settings, purpose: str, value: str) -> bytes:
    """Return a keyed digest. Digests of two purposes never match."""
    key = settings.session_secret.get_secret_value().encode()
    return hmac.new(key, f"{purpose}\n{value}".encode(), hashlib.sha256).digest()


def link_token(settings: Settings, purpose: str, row_id: UUID) -> str:
    """Return the token of a link. Only the id is stored, so a leaked row opens nothing."""
    return f"{row_id}.{digest(settings, purpose, str(row_id)).hex()}"


def read_link_token(settings: Settings, purpose: str, token: str) -> UUID | None:
    """Return the row id of a valid link token."""
    identifier = token.partition(".")[0]
    try:
        row_id = UUID(identifier)
    except ValueError:
        return None
    expected = link_token(settings, purpose, row_id)
    return row_id if hmac.compare_digest(expected.encode(), token.encode()) else None
