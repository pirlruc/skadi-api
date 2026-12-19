"""The HTTP client of sports-scraper. Its address comes from the operator, never from a request."""

from collections.abc import Callable

import httpx

from skadi.settings import Settings

_MAX_BYTES = 8 * 1024 * 1024

type Fetch = Callable[[str, dict[str, str]], bytes]


class SourceDown(Exception):
    """The calendar did not give a usable reply."""


class SourceMissing(SourceDown):
    """The calendar does not know the address."""


def http_fetch(settings: Settings) -> Fetch:
    """Build a reader of the configured calendar."""
    client = httpx.Client(
        base_url=f"{settings.scraper_api_base_url.rstrip('/')}/api/v1",
        timeout=httpx.Timeout(30, connect=5),
        headers={"accept": "application/json"},
    )

    def fetch(path: str, params: dict[str, str]) -> bytes:
        """Return the body of one reply."""
        try:
            with client.stream("GET", path, params=params) as reply:
                return _body(reply)
        except httpx.HTTPError as error:
            raise SourceDown(type(error).__name__) from error

    return fetch


def _body(reply: httpx.Response) -> bytes:
    """Check the status and stop reading a reply that is too large."""
    if reply.status_code == 404:
        raise SourceMissing("404")
    if reply.status_code != 200:
        raise SourceDown(str(reply.status_code))
    body = bytearray()
    for chunk in reply.iter_bytes():
        body += chunk
        if len(body) > _MAX_BYTES:
            raise SourceDown("too large")
    return bytes(body)
