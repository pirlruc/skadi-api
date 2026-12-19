"""One line of the table of past races."""

from datetime import datetime
from typing import Annotated
from uuid import UUID

from pydantic import Field

from skadi.fields import Body, Line
from skadi.history.matching import Series, Suggestion, certain, suggest
from skadi.history.models import PastRace


class PastRaceBody(Body):
    """A race that the team ran."""

    year: Annotated[int, Field(ge=2000, le=2100)]
    name: Line
    athletes: Annotated[int, Field(ge=0, le=1000)]
    distances: Annotated[str, Field(max_length=200)] = ""
    rating: Annotated[float, Field(ge=1, le=5)] | None = None
    notes: Annotated[str, Field(max_length=1000)] = ""


class Import(Body):
    """Many races at once. A race with the same year and name is replaced."""

    rows: Annotated[list[PastRaceBody], Field(min_length=1, max_length=1000)]


class PastRaceView(PastRaceBody):
    """A past race, and the series that it belongs to."""

    id: UUID
    series_key: str | None
    settled: bool
    suggestions: list[Suggestion]


class Choice(Body):
    """The right series, or none when the catalog does not have it."""

    series_key: Annotated[str, Field(min_length=1, max_length=300)] | None


def line_view(row: PastRace, series: list[Series]) -> PastRaceView:
    """Show a past race. Suggestions are only for open questions."""
    return PastRaceView(
        id=row.id,
        year=row.year,
        name=row.name,
        athletes=row.athletes,
        distances=row.distances,
        rating=row.rating,
        notes=row.notes,
        series_key=row.series_key,
        settled=row.settled,
        suggestions=[] if row.settled else suggest(row.name, series),
    )


def fill_line(row: PastRace, body: PastRaceBody, series: list[Series], now: datetime) -> None:
    """Write a line and look for its series. A choice that a person made stays."""
    if not row.settled:
        row.series_key = certain(suggest(body.name, series))
        row.settled = row.series_key is not None
    row.athletes, row.distances = body.athletes, body.distances
    row.rating, row.notes, row.created_at = body.rating, body.notes, now
