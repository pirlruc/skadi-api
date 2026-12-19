"""The HTTP client of the calendar."""

import threading
from collections.abc import Iterator
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

from skadi.catalog import client as source
from skadi.catalog.names import series_name
from skadi.settings import Settings


class _Server(BaseHTTPRequestHandler):
    """Answer by the last part of the path."""

    def do_GET(self) -> None:  # pylint: disable=invalid-name
        """Send a small, missing, broken, or endless reply."""
        status = {"missing": 404, "broken": 500}.get(self.path.split("/")[-1].split("?")[0], 200)
        body = self.path.encode() if "huge" not in self.path else b"x" * (9 * 1024 * 1024)
        self.send_response(status)
        self.send_header("content-length", str(len(body)))
        self.end_headers()
        try:
            self.wfile.write(body)
        except ConnectionError:
            self.close_connection = True

    def log_message(self, format: str, *args: object) -> None:
        """Stay quiet."""


@pytest.fixture
def address() -> Iterator[str]:
    """Address of a server on this machine."""
    server = HTTPServer(("127.0.0.1", 0), _Server)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{server.server_port}/"
    server.shutdown()
    server.server_close()


def test_reads_and_refuses(address: str) -> None:
    """Every failure has the same type, so a job is repeated."""
    fetch = source.http_fetch(Settings(scraper_api_base_url=address))
    assert fetch("/events", {"limit": "1"}) == b"/api/v1/events?limit=1"
    with pytest.raises(source.SourceMissing):
        fetch("/missing", {})
    for path in ("/broken", "/huge"):
        with pytest.raises(source.SourceDown):
            fetch(path, {})


def test_an_unreachable_calendar() -> None:
    """A refused connection is a calendar that is down."""
    fetch = source.http_fetch(Settings(scraper_api_base_url="http://127.0.0.1:9"))
    with pytest.raises(source.SourceDown):
        fetch("/events", {})


@pytest.mark.parametrize(
    ("name", "series"),
    [
        ("Trail de Sintra 2027", "trail de sintra"),
        ("27.ª Corrida do Tejo", "corrida do tejo"),
        ("3ª Edição - Trail dos Moinhos", "trail dos moinhos"),
        ("10 km da Aldeia", "10 km da aldeia"),
    ],
)
def test_series_names(name: str, series: str) -> None:
    """The edition is not part of the name."""
    assert series_name(name) == series
