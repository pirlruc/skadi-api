"""The body of a race that a team adds itself."""

from datetime import date, time
from decimal import Decimal
from typing import Annotated, Literal
from uuid import UUID

from pydantic import AwareDatetime, Field

from skadi.fields import Body, Latitude, Line, Longitude

Link = Annotated[str, Field(max_length=2000, pattern=r"^https?://[^\s]+$")]
Metres = Annotated[int, Field(ge=0, le=30_000)]
Kilometres = Annotated[float, Field(gt=0, le=1000)]
Euros = Annotated[Decimal, Field(ge=0, le=10_000, decimal_places=2)]


class CustomDistance(Body):
    """A distance. Send its id back to keep the enrollments that use it."""

    id: UUID | None = None
    name: Line
    distance_km: Kilometres
    elevation_gain_m: Metres | None = None
    elevation_loss_m: Metres | None = None
    start_datetime: AwareDatetime | None = None
    is_youth: bool = False
    gpx_url: Link | None = None


class CustomPhase(Body):
    """A price for every distance during a period."""

    phase_name: Line
    opens_at: AwareDatetime
    closes_at: AwareDatetime
    price_eur: Euros


class CustomRace(Body):
    """A race that the calendar does not have."""

    name: Line
    event_type: Literal["road", "trail", "walk", "cross_country", "track", "ocr"]
    municipality: Line
    district: Line
    latitude: Latitude | None = None
    longitude: Longitude | None = None
    start_date: date
    start_time: time | None = None
    status: Literal["upcoming", "cancelled", "completed"] = "upcoming"
    registration_url: Link | None = None
    official_url: Link | None = None
    results_url: Link | None = None
    regulamento_url: Link | None = None
    guia_do_atleta_url: Link | None = None
    distances: Annotated[list[CustomDistance], Field(min_length=1, max_length=30)]
    phases: Annotated[list[CustomPhase], Field(max_length=20)] = []
