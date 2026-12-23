"""Open, find, rotate, and close sessions."""

from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Literal

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from skadi.auth.models import AuthSession, RefreshToken, User
from skadi.config import Settings
from skadi.deps import Context
from skadi.tokens import digest, new_token

type Client = Literal["web", "mobile"]


ACCESS = timedelta(minutes=15)


_WEB = timedelta(days=30)


_WEB_IDLE = timedelta(days=7)


MOBILE = timedelta(days=60)


# A phone that keeps refreshing signs in again after this long.
ABSOLUTE = timedelta(days=180)


_SEEN = timedelta(minutes=5)


@dataclass(frozen=True)
class Opened:
    """A new session with the raw tokens, which exist only in this reply."""

    session: AuthSession
    token: str
    refresh: str | None


def csrf_token(settings: Settings, session: AuthSession) -> str:
    """Return the value a browser must repeat in a header for every change."""
    return digest(settings, "csrf", str(session.id)).hex()


def open_session(app: Context, db: Session, user: User, client: Client, device: str) -> Opened:
    """Store a session and return its tokens."""
    now, token = app.now(), new_token()
    mobile = client == "mobile"
    session = AuthSession(
        user_id=user.id,
        client=client,
        device=device,
        token_hash=digest(app.settings, "session", token),
        token_expires_at=now + (ACCESS if mobile else _WEB),
        expires_at=now + (MOBILE if mobile else _WEB),
        created_at=now,
        last_seen_at=now,
    )
    db.add(session)
    db.flush()
    return Opened(session, token, add_refresh(app, db, session) if mobile else None)


def add_refresh(app: Context, db: Session, session: AuthSession) -> str:
    """Store a refresh token for a session and return it."""
    refresh = new_token()
    hashed = digest(app.settings, "refresh", refresh)
    db.add(RefreshToken(token_hash=hashed, session_id=session.id))
    return refresh


def find_session(app: Context, db: Session, token: str) -> tuple[AuthSession, User] | None:
    """Return the live session of a token and its user."""
    now = app.now()
    hashed = digest(app.settings, "session", token)
    session = db.scalar(select(AuthSession).where(AuthSession.token_hash == hashed))
    if session is None or not _alive(session, now):
        return None
    user = db.get(User, session.user_id)
    if user is None or user.disabled_at is not None:
        return None
    if now - session.last_seen_at > _SEEN:
        session.last_seen_at = now
        db.commit()
    return session, user


def _alive(session: AuthSession, now: datetime) -> bool:
    """Tell whether the token may still be used."""
    idle = session.client == "web" and now - session.last_seen_at > _WEB_IDLE
    return session.token_expires_at > now and not idle


def close_all(db: Session, user: User, keep: AuthSession | None = None) -> None:
    """End every session of a user, except the given one."""
    ended = delete(AuthSession).where(AuthSession.user_id == user.id)
    if keep is not None:
        ended = ended.where(AuthSession.id != keep.id)
    db.execute(ended)


def prune(db: Session, now: datetime) -> None:
    """Delete sessions that can no longer be used or refreshed."""
    db.execute(delete(AuthSession).where(AuthSession.expires_at <= now))
