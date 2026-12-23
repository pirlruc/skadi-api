"""Rotate the refresh tokens of a phone."""

from sqlalchemy.orm import Session

from skadi.auth.models import AuthSession, RefreshToken
from skadi.auth.sessions import ABSOLUTE, ACCESS, MOBILE, Opened, add_refresh
from skadi.deps import Context
from skadi.tokens import digest, new_token


def rotate(app: Context, db: Session, refresh: str) -> Opened | None:
    """Exchange a refresh token. A second use means a copy exists, so the session ends."""
    now = app.now()
    row = db.get(RefreshToken, digest(app.settings, "refresh", refresh), with_for_update=True)
    session = db.get(AuthSession, row.session_id) if row else None
    if row is None or session is None:
        return None
    if row.used_at is not None or session.expires_at <= now or now - session.created_at >= ABSOLUTE:
        db.delete(session)
        db.commit()
        return None
    row.used_at = now
    token = new_token()
    session.token_hash = digest(app.settings, "session", token)
    session.token_expires_at = now + ACCESS
    session.expires_at = min(now + MOBILE, session.created_at + ABSOLUTE)
    session.last_seen_at = now
    return Opened(session, token, add_refresh(app, db, session))
