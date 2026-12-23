"""Startup checks, health, errors, and logs."""

from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from pydantic import SecretStr
from sqlalchemy import Engine

from kit import Town
from skadi import __version__, main
from skadi.app import create_app
from skadi.config import Settings, validate_settings
from skadi.errors import Problem
from skadi.health import Health
from skadi.logging import REDACTED, configure_logging, log


def test_health_and_headers(town: Town) -> None:
    """Both checks answer, with the security headers."""
    visitor = town.visitor()
    reply = visitor.call("GET", "/health")
    assert Health.model_validate_json(reply.content) == Health(status="ok", version=__version__)
    assert reply.headers["cache-control"] == "no-store"
    assert reply.headers["x-content-type-options"] == "nosniff"
    assert visitor.get("/ready", Health).status == "ready"


def test_ready_reports_a_missing_database() -> None:
    """Readiness fails with a problem document."""
    settings = Settings(database_url="postgresql+psycopg://x:x@127.0.0.1:1/x")
    with TestClient(create_app(settings)) as client:
        reply = client.get("/api/v1/ready")
    assert reply.status_code == 503
    assert reply.headers["content-type"] == "application/problem+json"
    assert Problem.model_validate_json(reply.content).code == "database_unavailable"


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


def test_build_uses_the_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    """The factory reads the environment."""
    monkeypatch.setenv("SESSION_SECRET", "s" * 32)
    monkeypatch.setenv("AUDIT_SECRET", "a" * 32)
    monkeypatch.setenv("PUBLIC_URL", "https://example.org")
    assert main.build().title == "skadi-api"


def test_log_hides_every_field_that_is_not_listed(caplog: pytest.LogCaptureFixture) -> None:
    """A line is JSON, and an unknown field never shows its value."""
    configure_logging()
    log("job", kind="sync", name="Ana")
    (line,) = caplog.messages
    assert '"kind": "sync"' in line
    assert f'"name": "{REDACTED}"' in line
    assert "Ana" not in line


def test_migrations_go_down_and_up(clean: Engine) -> None:  # pylint: disable=unused-argument
    """Every revision can be undone, and the tables match the models."""
    config = Config("alembic.ini")
    command.downgrade(config, "base")
    command.upgrade(config, "head")
    command.check(config)


def test_migrations_wait_for_a_lock_only_a_short_time() -> None:
    """SQL-MIG-002: the session of every migration and the newest revision set lock_timeout."""
    root = Path(__file__).parents[1] / "alembic"
    assert "SET lock_timeout" in (root / "env.py").read_text(encoding="utf-8")
    assert "lock_timeout = '5s'" in (root / "versions" / "r0010_pin_citext.py").read_text("utf-8")
