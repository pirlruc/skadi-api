"""Startup checks, health, errors, and logs."""

import pytest

from skadi import main
from skadi.logging import REDACTED, configure_logging, log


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
