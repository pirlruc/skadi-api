"""Process settings. They come only from the environment."""

from typing import Annotated

from pydantic import BeforeValidator, Field, IPvAnyNetwork, SecretStr
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict

from skadi.logging import log

_MIN_SECRET = 32
_PLACEHOLDER = "change-me"


def _split(value: object) -> object:
    """Read the list of networks from one variable."""
    if isinstance(value, str):
        return [part.strip() for part in value.split(",") if part.strip()]
    return value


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
    # With false the worker plans no job that calls the scraper. A smoke run turns it off.
    catalog_sync: bool = True
    smtp_host: str = "127.0.0.1"
    smtp_port: int = 1025
    smtp_user: str = ""
    smtp_password: SecretStr = SecretStr("")
    # STARTTLS. Off only for a local test server.
    smtp_tls: bool = True
    mail_from: str = "Skadi <skadi@localhost>"
    # With false, only an invited address can create an account.
    registration_open: bool = True
    # Networks of the proxies that may write X-Forwarded-For, as a comma-separated list of CIDRs.
    # A request from any other address is taken at its word only for its own address.
    trusted_proxy_networks: Annotated[list[IPvAnyNetwork], NoDecode, BeforeValidator(_split)] = (
        Field(default_factory=list)
    )
    # Deprecated: a number of proxies, which stands for the private networks. Use the list.
    trusted_proxies: Annotated[int, Field(ge=0, le=5)] = 0
    # How many password hashes may run at once. Each one takes 64 MiB. Without a value, a quarter of
    # the memory of the container, at most one per processor.
    password_hash_slots: Annotated[int, Field(ge=1, le=16)] | None = None
    # How long a request waits for a slot before it gets 503.
    password_hash_wait_seconds: Annotated[float, Field(gt=0, le=30)] = 2.0


def load_settings() -> Settings:
    """Load settings from the environment."""
    return Settings()


def _check_options(settings: Settings) -> None:
    """Refuse a mail setting that sends a password in the open, and name a deprecated one."""
    if settings.trusted_proxies and not settings.trusted_proxy_networks:
        log("deprecated_setting", code="trusted_proxies")
    if settings.smtp_user and not settings.smtp_tls:
        raise SystemExit("SMTP_USER needs SMTP_TLS=true, or the password goes out in the open")


def validate_settings(settings: Settings) -> None:
    """Refuse a secret that is missing, short, or copied from the example file."""
    secrets = {"SESSION_SECRET": settings.session_secret, "AUDIT_SECRET": settings.audit_secret}
    for name, value in secrets.items():
        secret = value.get_secret_value()
        if len(secret) < _MIN_SECRET or secret.startswith(_PLACEHOLDER):
            raise SystemExit(f"{name} must be a random value of 32 characters or more")
    _check_options(settings)
    secure_origin = settings.public_url.startswith("https://")
    if settings.cookie_secure and not secure_origin:
        raise SystemExit("PUBLIC_URL must use https unless COOKIE_SECURE=false")
