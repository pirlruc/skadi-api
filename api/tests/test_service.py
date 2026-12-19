"""Startup checks, health, errors, and logs."""

import pytest
import structlog
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from pydantic import SecretStr
from sqlalchemy import Engine
from structlog.testing import CapturingLogger

from skadi import __version__, main
from skadi.app import create_app
from skadi.errors import Problem
from skadi.health import Health
from skadi.logging import REDACTED, configure_logging, get_logger, redact
from skadi.settings import Settings, validate_settings


def test_health_and_headers(client: TestClient) -> None:
    """Both checks answer, with the security headers."""
    reply = client.get("/api/v1/health")
    assert Health.model_validate_json(reply.content) == Health(status="ok", version=__version__)
    assert reply.headers["cache-control"] == "no-store"
    assert reply.headers["x-content-type-options"] == "nosniff"
    assert Health.model_validate_json(client.get("/api/v1/ready").content).status == "ready"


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
    settings = Settings(session_secret=SecretStr("s" * 32), public_url="http://example.org")
    with pytest.raises(SystemExit, match="PUBLIC_URL"):
        validate_settings(settings)


def test_build_uses_the_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    """The factory reads the environment."""
    monkeypatch.setenv("SESSION_SECRET", "s" * 32)
    monkeypatch.setenv("PUBLIC_URL", "https://example.org")
    assert main.build().title == "skadi-api"


def test_log_hides_every_field_that_is_not_listed() -> None:
    """An unknown field never shows its value."""
    event = redact(None, "info", {"event": "x", "status": "done", "email": "a@example.org"})
    assert event == {"event": "x", "status": "done", "email": REDACTED}


def test_logger_writes_json() -> None:
    """A line is JSON, and a name is not in it."""
    configure_logging()
    sink = CapturingLogger()
    structlog.configure(logger_factory=lambda: sink)
    get_logger().info("job", kind="sync", name="Ana")
    line = str(sink.calls)
    assert '"kind": "sync"' in line
    assert "Ana" not in line


def test_migrations_go_down_and_up(clean: Engine) -> None:  # pylint: disable=unused-argument
    """Every revision can be undone, and the tables match the models."""
    config = Config("alembic.ini")
    command.downgrade(config, "base")
    command.upgrade(config, "head")
    command.check(config)
