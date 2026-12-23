"""Startup checks, health, errors, and logs."""

import pytest
from pydantic import SecretStr

from skadi.config import Settings, validate_settings


@pytest.mark.parametrize("secret", ["", "short", "change-me-change-me-change-me-change-me"])
def test_weak_secret_is_refused(secret: str) -> None:
    """The process does not start with a weak secret."""
    settings = Settings(session_secret=SecretStr(secret), public_url="https://example.org")
    with pytest.raises(SystemExit, match="SESSION_SECRET"):
        validate_settings(settings)


def test_secure_cookies_need_https() -> None:
    """Secure cookies and a plain address do not fit."""
    secret = SecretStr("s" * 32)
    settings = Settings(session_secret=secret, audit_secret=secret, public_url="http://example.org")
    with pytest.raises(SystemExit, match="PUBLIC_URL"):
        validate_settings(settings)
