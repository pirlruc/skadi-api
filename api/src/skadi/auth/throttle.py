"""Attempt limits that hold for every process, because the database counts them."""

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime, timedelta
from ipaddress import IPv4Address, IPv4Network, IPv6Address, IPv6Network, ip_address, ip_network

from fastapi import Request
from sqlalchemy import case, delete
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from skadi.auth.models import Throttle
from skadi.config import Settings
from skadi.deps import Context
from skadi.errors import ApiError
from skadi.tokens import digest


@dataclass(frozen=True)
class Limit:
    """How many attempts one key may make in a window."""

    name: str
    attempts: int
    window: timedelta


# Both limits count an address and the place it is tried from, so a stranger cannot lock somebody
# out from another place. The guessing of one place is limited by LOGIN_IP.
LOGIN_PAIR = Limit("login-pair", 5, timedelta(minutes=15))
LOGIN_PAIR_HOUR = Limit("login-pair-hour", 20, timedelta(hours=1))
LOGIN_IP = Limit("login-ip", 30, timedelta(minutes=15))
MAIL_ADDRESS = Limit("mail-address", 5, timedelta(hours=1))
MAIL_IP = Limit("mail-ip", 20, timedelta(hours=1))


type Network = IPv4Network | IPv6Network

_PRIVATE = tuple(
    ip_network(name)
    for name in (
        "127.0.0.0/8",
        "10.0.0.0/8",
        "172.16.0.0/12",
        "192.168.0.0/16",
        "::1/128",
        "fc00::/7",
    )
)
_LISTED_HOPS = 10


def proxy_policy(settings: Settings) -> tuple[list[Network], int]:
    """Return the networks of the proxies and how many entries of the header may be read."""
    if settings.trusted_proxy_networks:
        return list(settings.trusted_proxy_networks), _LISTED_HOPS
    if settings.trusted_proxies:
        return list(_PRIVATE), settings.trusted_proxies
    return [], 0


def _read(text: str) -> IPv4Address | IPv6Address | None:
    """Read an address, or nothing when the text is not one."""
    try:
        return ip_address(text.strip())
    except ValueError:
        return None


def client_ip(peer: str, header: str, networks: Sequence[Network], max_hops: int) -> str:
    """Return the caller's address. Only entries that a listed proxy added count.

    The header is read from the right. A listed address is a proxy and is skipped, the first other
    address is the caller, and text that is not an address stops the walk at the last proxy.
    """
    found = _read(peer)
    if found is None or not any(found in network for network in networks):
        return peer
    last = peer
    for entry in list(reversed(header.split(",")))[:max_hops]:
        address = _read(entry)
        if address is None:
            return last
        if not any(address in network for network in networks):
            return str(address)
        last = str(address)
    return last


def caller_address(request: Request, settings: Settings) -> str:
    """Return the address of the caller of a request."""
    peer = request.client.host if request.client else "unknown"
    networks, hops = proxy_policy(settings)
    return client_ip(peer, request.headers.get("x-forwarded-for", ""), networks, hops)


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
    spend(app, db, MAIL_IP, caller_address(request, app.settings))
    spend(app, db, MAIL_ADDRESS, email)


def forgive(app: Context, db: Session, limit: Limit, value: str) -> None:
    """Forget the attempts of a key after a success."""
    key = digest(app.settings, limit.name, value.casefold())
    db.execute(delete(Throttle).where(Throttle.key == key))


def prune(db: Session, now: datetime) -> None:
    """Delete the windows that are over."""
    db.execute(delete(Throttle).where(Throttle.resets_at <= now))
