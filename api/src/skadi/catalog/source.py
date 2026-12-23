"""Read lists, races, and news from the API of sports-scraper."""

from collections.abc import Iterator
from datetime import datetime
from uuid import UUID

from pydantic import BaseModel

from skadi.catalog.client import Fetch, SourceDown
from skadi.catalog.facts import Facts

_PAGE = "100"


class _Listed(BaseModel):
    """The part of a list entry that the copy needs."""

    id: UUID


class _Page(BaseModel):
    """One page of races."""

    items: list[_Listed]
    next_cursor: str | None = None


class Change(BaseModel):
    """One entry of the change feed."""

    id: UUID
    event_id: UUID
    change_type: str
    old_value: str
    new_value: str
    detected_at: datetime


class _ChangePage(BaseModel):
    """One page of the change feed."""

    items: list[Change]
    next_cursor: str | None = None


class Elevation(BaseModel):
    """Distance in kilometres and height in metres, point by point."""

    samples: list[tuple[float, float]]


def _next(page_cursor: str | None, seen: set[str]) -> str | None:
    """Return the cursor of the next page. A cursor that came before stops the read."""
    if page_cursor is None or page_cursor == "":
        return None
    if page_cursor in seen:
        raise SourceDown("the cursor of the calendar does not move")
    seen.add(page_cursor)
    return page_cursor


def listed_ids(fetch: Fetch, updated_since: datetime | None) -> Iterator[UUID]:
    """Yield the ids of the races, or of those that changed since a moment."""
    params = {"limit": _PAGE}
    if updated_since is not None:
        params["updated_since"] = updated_since.isoformat()
    seen: set[str] = set()
    while True:
        page = _Page.model_validate_json(fetch("/events", params))
        yield from (item.id for item in page.items)
        cursor = _next(page.next_cursor, seen)
        if cursor is None:
            return
        params["cursor"] = cursor


def changes(fetch: Fetch, since: datetime) -> Iterator[Change]:
    """Yield the entries of the change feed, oldest first."""
    params = {"limit": _PAGE, "since": since.isoformat()}
    seen: set[str] = set()
    while True:
        page = _ChangePage.model_validate_json(fetch("/events/changes", params))
        yield from page.items
        cursor = _next(page.next_cursor, seen)
        if cursor is None:
            return
        params["cursor"] = cursor


def read_facts(fetch: Fetch, event_id: UUID) -> Facts:
    """Read one race."""
    facts = Facts.model_validate_json(fetch(f"/events/{event_id}", {}))
    facts.clean()
    return facts


def read_elevation(fetch: Fetch, distance_id: UUID) -> Elevation:
    """Read the height profile of a distance."""
    return Elevation.model_validate_json(fetch(f"/distances/{distance_id}/elevation", {}))
