"""Startup checks, health, errors, and logs."""

from fastapi.testclient import TestClient

from kit import Town
from skadi import __version__
from skadi.app import create_app
from skadi.config import Settings
from skadi.errors import Problem
from skadi.health import Health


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
