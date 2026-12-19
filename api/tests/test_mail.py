"""The mail server."""

import pytest
from pydantic import SecretStr

from skadi.jobs.queue import enqueue
from skadi.mail import Mail, smtp_sender, to_message
from skadi.settings import Settings
from tests.kit import Town


def test_mail_about_a_deleted_row_is_dropped(town: Town) -> None:
    """The job ends, because there is nobody to write to."""
    missing = "00000000-0000-0000-0000-000000000000"
    with town.app.sessions() as db:
        for about in ("exists", "invite", "verify"):
            enqueue(db, town.world.now, "mail", {"about": about, "id": missing})
        db.commit()
    town.work()
    assert not town.world.mails


class _Server:
    """Stand-in for `smtplib.SMTP` that records the conversation."""

    said: list[str] = []

    def __init__(self, host: str, port: int, timeout: int) -> None:
        """Record the connection."""
        self.said.append(f"connect {host} {port} {timeout}")

    def __enter__(self) -> "_Server":
        """Open."""
        return self

    def __exit__(self, *_: object) -> None:
        """Close."""

    def starttls(self, context: object) -> None:
        """Record the encryption."""
        assert context is not None
        self.said.append("tls")

    def login(self, user: str, password: str) -> None:
        """Record the sign-in."""
        self.said.append(f"login {user} {password}")

    def send_message(self, message: object) -> None:
        """Record the message."""
        self.said.append(str(message))


def test_mail_goes_out_encrypted(monkeypatch: pytest.MonkeyPatch) -> None:
    """STARTTLS comes before the password."""
    monkeypatch.setattr("skadi.mail.smtplib.SMTP", _Server)
    settings = Settings(smtp_host="mail", smtp_user="u", smtp_password=SecretStr("p"))
    smtp_sender(settings)(Mail("ana@example.org", "Olá", "Texto"))
    smtp_sender(Settings(smtp_tls=False))(Mail("ana@example.org", "Olá", "Texto"))
    assert _Server.said[:3] == ["connect mail 1025 20", "tls", "login u p"]
    assert "To: ana@example.org" in _Server.said[3]
    assert len(_Server.said) == 6


def test_a_header_cannot_be_injected() -> None:
    """A line break in an address is refused."""
    with pytest.raises(ValueError, match="linefeed"):
        to_message(Mail("a@example.org\nBcc: b@example.org", "Olá", "Texto"), "s@example.org")
