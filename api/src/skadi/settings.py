"""Process settings. They come only from the environment."""

from typing import Annotated

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

_MIN_SECRET = 32
_PLACEHOLDER = "change-me"


class Settings(BaseSettings):
    """Runtime configuration."""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = "postgresql+psycopg://skadi:skadi@127.0.0.1:54331/skadi"
    # Keys the digests of session, refresh, and mail tokens.
    session_secret: SecretStr = SecretStr("")
    # Derives the key that signs the audit logs. A new value breaks the check of old entries.
    audit_secret: SecretStr = SecretStr("")
    # Address people open in a browser. Links in mail point at it.
    public_url: str = "http://127.0.0.1:5183"
    # Off only for a local stack without HTTPS.
    cookie_secure: bool = True
    scraper_api_base_url: str = "http://127.0.0.1:8000"
    smtp_host: str = "127.0.0.1"
    smtp_port: int = 1025
    smtp_user: str = ""
    smtp_password: SecretStr = SecretStr("")
    # STARTTLS. Off only for a local test server.
    smtp_tls: bool = True
    mail_from: str = "Skadi <skadi@localhost>"
    # With false, only an invited address can create an account.
    registration_open: bool = True
    # Number of proxies in front of the API that append to X-Forwarded-For.
    trusted_proxies: Annotated[int, Field(ge=0, le=5)] = 0


def load_settings() -> Settings:
    """Load settings from the environment."""
    return Settings()


def validate_settings(settings: Settings) -> None:
    """Refuse a secret that is missing, short, or copied from the example file."""
    secrets = {"SESSION_SECRET": settings.session_secret, "AUDIT_SECRET": settings.audit_secret}
    for name, value in secrets.items():
        secret = value.get_secret_value()
        if len(secret) < _MIN_SECRET or secret.startswith(_PLACEHOLDER):
            raise SystemExit(f"{name} must be a random value of 32 characters or more")
    secure_origin = settings.public_url.startswith("https://")
    if settings.cookie_secure and not secure_origin:
        raise SystemExit("PUBLIC_URL must use https unless COOKIE_SECURE=false")
