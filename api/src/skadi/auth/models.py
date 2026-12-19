"""Tables of accounts and sessions."""

from datetime import datetime
from uuid import UUID

from sqlalchemy import CheckConstraint, ForeignKey, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from skadi.models import Base, Email, Key, UserRef


class User(Base):
    """An account. It holds an alias, never a legal name."""

    __tablename__ = "users"

    id: Mapped[Key]
    email: Mapped[Email] = mapped_column(unique=True)
    alias: Mapped[str]
    password_hash: Mapped[str | None]
    created_at: Mapped[datetime]
    email_verified_at: Mapped[datetime | None]
    disabled_at: Mapped[datetime | None]


class ExternalIdentity(Base):
    """An account at an OpenID Connect provider. No route uses it yet."""

    __tablename__ = "external_identities"
    __table_args__ = (UniqueConstraint("issuer", "subject"),)

    id: Mapped[Key]
    user_id: Mapped[UserRef]
    issuer: Mapped[str]
    subject: Mapped[str]


class AuthSession(Base):
    """A signed-in browser or phone. The raw tokens are never stored."""

    __tablename__ = "auth_sessions"
    __table_args__ = (CheckConstraint("client in ('web', 'mobile')", name="client"),)

    id: Mapped[Key]
    user_id: Mapped[UserRef]
    client: Mapped[str]
    device: Mapped[str]
    # Session cookie of a browser, or the current access token of a phone.
    token_hash: Mapped[bytes] = mapped_column(unique=True)
    token_expires_at: Mapped[datetime]
    expires_at: Mapped[datetime]
    created_at: Mapped[datetime]
    last_seen_at: Mapped[datetime]


class RefreshToken(Base):
    """A refresh token of a phone. Used ones stay, so a second use is noticed."""

    __tablename__ = "refresh_tokens"

    token_hash: Mapped[bytes] = mapped_column(primary_key=True)
    session_id: Mapped[UUID] = mapped_column(
        ForeignKey("auth_sessions.id", ondelete="CASCADE"), index=True
    )
    used_at: Mapped[datetime | None]


class MailToken(Base):
    """A pending link in a mail. The token is derived from the id, so it is not stored."""

    __tablename__ = "mail_tokens"
    __table_args__ = (CheckConstraint("purpose in ('verify', 'reset')", name="purpose"),)

    id: Mapped[Key]
    user_id: Mapped[UserRef]
    purpose: Mapped[str]
    expires_at: Mapped[datetime]


class Throttle(Base):
    """Attempts in the current window of one key. The key is a digest."""

    __tablename__ = "throttles"

    key: Mapped[bytes] = mapped_column(primary_key=True)
    resets_at: Mapped[datetime] = mapped_column(index=True)
    attempts: Mapped[int]
