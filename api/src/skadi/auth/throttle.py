"""Attempt limits that hold for every process, because the database counts them."""

from dataclasses import dataclass
from datetime import datetime, timedelta

from fastapi import Request
from sqlalchemy import case, delete
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from skadi.auth.models import Throttle
from skadi.deps import Context
from skadi.errors import ApiError
from skadi.tokens import digest


@dataclass(frozen=True)
class Limit:
    """How many attempts one key may make in a window."""

    name: str
    attempts: int
    window: timedelta


# The limit for an address alone is wide, so a stranger cannot lock somebody out quickly.
LOGIN_PAIR = Limit("login-pair", 5, timedelta(minutes=15))
LOGIN_ADDRESS = Limit("login-address", 50, timedelta(hours=1))
LOGIN_IP = Limit("login-ip", 30, timedelta(minutes=15))
MAIL_ADDRESS = Limit("mail-address", 5, timedelta(hours=1))
MAIL_IP = Limit("mail-ip", 20, timedelta(hours=1))


def client_ip(request: Request, trusted_proxies: int) -> str:
    """Return the caller's address. Only entries added by trusted proxies count."""
    peer = request.client.host if request.client else "unknown"
    if not trusted_proxies:
        return peer
    hops = [hop.strip() for hop in request.headers.get("x-forwarded-for", "").split(",")]
    return hops[-trusted_proxies] if len(hops) >= trusted_proxies and hops[0] else peer


def spend(app: Context, db: Session, limit: Limit, value: str) -> None:
    """Count one attempt and refuse it above the limit."""
    now = app.now()
    key = digest(app.settings, limit.name, value.casefold())
    fresh = insert(Throttle).values(key=key, resets_at=now + limit.window, attempts=1)
    over = Throttle.resets_at <= now
    attempts: int | None = db.scalar(
        fresh.on_conflict_do_update(
            index_elements=[Throttle.key],
            set_={
                "attempts": case((over, 1), else_=Throttle.attempts + 1),
                "resets_at": case((over, now + limit.window), else_=Throttle.resets_at),
            },
        ).returning(Throttle.attempts)
    )
    db.commit()
    if attempts is not None and attempts > limit.attempts:
        raise ApiError(429, "too_many_attempts", "Demasiadas tentativas. Tenta mais tarde.")


def spend_mail(request: Request, app: Context, db: Session, email: str) -> None:
    """Limit how many mails one caller or one address can cause."""
    spend(app, db, MAIL_IP, client_ip(request, app.settings.trusted_proxies))
    spend(app, db, MAIL_ADDRESS, email)


def forgive(app: Context, db: Session, limit: Limit, value: str) -> None:
    """Forget the attempts of a key after a success."""
    key = digest(app.settings, limit.name, value.casefold())
    db.execute(delete(Throttle).where(Throttle.key == key))


def prune(db: Session, now: datetime) -> None:
    """Delete the windows that are over."""
    db.execute(delete(Throttle).where(Throttle.resets_at <= now))
