"""Plain-text mail in Portuguese. A mail names the action and a link, and no personal data."""

import smtplib
import ssl
from collections.abc import Callable
from dataclasses import dataclass
from email.message import EmailMessage

from skadi.settings import Settings

_TIMEOUT = 20


@dataclass(frozen=True)
class Mail:
    """One message."""

    to: str
    subject: str
    text: str


type Sender = Callable[[Mail], None]


def to_message(mail: Mail, sender: str) -> EmailMessage:
    """Build the message. `EmailMessage` refuses line breaks in headers."""
    message = EmailMessage()
    message["From"] = sender
    message["To"] = mail.to
    message["Subject"] = mail.subject
    message["Auto-Submitted"] = "auto-generated"
    message.set_content(mail.text)
    return message


def smtp_sender(settings: Settings) -> Sender:
    """Return a function that sends one mail through the configured server."""

    def send(mail: Mail) -> None:
        """Open a connection, sign in when configured, and send."""
        with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=_TIMEOUT) as server:
            if settings.smtp_tls:
                server.starttls(context=ssl.create_default_context())
            if settings.smtp_user:
                server.login(settings.smtp_user, settings.smtp_password.get_secret_value())
            server.send_message(to_message(mail, settings.mail_from))

    return send
