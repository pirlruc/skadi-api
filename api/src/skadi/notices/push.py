"""Web Push without content.

A push only wakes the app, which then reads the notices with its own session. So the push service of
the browser learns nothing, and no message has to be encrypted for it.
"""

import json
from collections.abc import Callable
from datetime import datetime, timedelta
from urllib.parse import urlsplit

import httpx

from skadi.settings import Settings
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


def http_push() -> Push:
    """Return a function that wakes one browser and gives the status of the reply."""
    client = httpx.Client(timeout=10, follow_redirects=False)

    def push(address: str, header: str) -> int:
        """Send an empty push that waits at most a day for the device."""
        reply = client.post(address, headers={"authorization": header, "ttl": "86400"})
        return reply.status_code

    return push
