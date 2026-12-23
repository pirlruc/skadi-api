"""The HTTP client of the calendar."""

import pytest

from skadi.catalog import client as source
from skadi.config import Settings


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
