"""Web Push without content.

A push only wakes the app, which then reads the notices with its own session. So the push service of
the browser learns nothing, and no message has to be encrypted for it.
"""

import json
import socket
from collections.abc import Callable
from datetime import datetime, timedelta
from ipaddress import ip_address
from urllib.parse import urlsplit

import httpx

from skadi.config import Settings
from skadi.signing import b64, derive, point, sign

# These addresses come from browsers, and the server sends requests to them. So only known
# services are allowed.
_SERVICES = (
    ".fcm.googleapis.com",
    ".updates.push.services.mozilla.com",
    ".push.apple.com",
    ".notify.windows.com",
)
GONE = (404, 410)

type Push = Callable[[str, str], int]


def is_push_service(address: str) -> bool:
    """Tell whether an address belongs to the push service of a browser."""
    try:
        parts = urlsplit(address)
        port = parts.port
    except ValueError:
        return False
    plain = parts.scheme == "https" and port in (None, 443) and parts.username is None
    # The dot in front keeps `fcm.googleapis.com` from matching a longer name.
    return plain and f".{parts.hostname}".endswith(_SERVICES)


def push_key(settings: Settings) -> str:
    """Return the public key that a browser needs to subscribe."""
    return b64(point(derive(settings, "skadi/push-key/1")))


def authorization(settings: Settings, address: str, now: datetime) -> str:
    """Build the VAPID header (RFC 8292). It proves that the push comes from this server."""
    parts = urlsplit(address)
    claims = {
        "aud": f"https://{parts.hostname}",
        "exp": int((now + timedelta(hours=12)).timestamp()),
        "sub": settings.public_url,
    }
    texts = [json.dumps(item).encode() for item in ({"typ": "JWT", "alg": "ES256"}, claims)]
    signed = ".".join(b64(text) for text in texts)
    key = derive(settings, "skadi/push-key/1")
    return f"vapid t={signed}.{b64(sign(key, signed.encode()))}, k={b64(point(key))}"


REFUSED = 0
type Resolve = Callable[[str], list[str]]


def _resolve(host: str) -> list[str]:
    """Return the addresses of a name."""
    try:
        found = socket.getaddrinfo(host, 443, type=socket.SOCK_STREAM)
    except OSError:
        return []
    return sorted({str(item[4][0]) for item in found})


def http_push(resolve: Resolve = _resolve, public_only: bool = True) -> Push:
    """Return a function that wakes one browser and gives the status of the reply.

    The name is resolved here, every address has to be public, and the request goes to that address
    with the name in the header, so a second lookup cannot lead somewhere else. Only the status of
    the reply is read.
    """
    client = httpx.Client(timeout=10, follow_redirects=False)

    def push(address: str, header: str) -> int:
        """Send an empty push that waits at most a day for the device."""
        parts = urlsplit(address)
        found = resolve(parts.hostname or "")
        if not found or (public_only and not all(ip_address(item).is_global for item in found)):
            return REFUSED
        host = f"[{found[0]}]" if ":" in found[0] else found[0]
        netloc = f"{host}:{parts.port}" if parts.port else host
        wanted = parts.hostname or ""
        headers = {"authorization": header, "ttl": "86400", "host": parts.netloc.rsplit("@", 1)[-1]}
        with client.stream(
            "POST",
            parts._replace(netloc=netloc).geturl(),
            headers=headers,
            extensions={"sni_hostname": wanted},
        ) as reply:
            return reply.status_code

    return push
