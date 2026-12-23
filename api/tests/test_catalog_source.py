"""The HTTP client of the calendar."""

from datetime import UTC, datetime

import pytest

from skadi.catalog import client as source
from skadi.catalog.names import series_name
from skadi.catalog.source import changes, listed_ids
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


def test_a_cursor_that_does_not_move_stops_the_paging() -> None:
    """A calendar that repeats a cursor would be read forever."""
    calls: list[dict[str, str]] = []

    def fetch(_path: str, params: dict[str, str]) -> bytes:
        calls.append(dict(params))
        assert len(calls) < 20, "the paging never stops"
        return b'{"items": [], "next_cursor": "same"}'

    with pytest.raises(source.SourceDown):
        list(listed_ids(fetch, None))
    with pytest.raises(source.SourceDown):
        list(changes(fetch, datetime(2027, 1, 1, tzinfo=UTC)))
    assert len(calls) == 4
