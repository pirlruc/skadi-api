"""Distances and price phases of a race, in the words of the sports-scraper API."""

from datetime import datetime
from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel


def web_link(address: str | None) -> str | None:
    """Keep an address only when a browser can open it without running code."""
    return address if address and address.startswith(("https://", "http://")) else None


class Distance(BaseModel):
    """One distance of a race."""

    id: UUID
    name: str
    distance_km: float
    distance_bucket: str = ""
    sub_discipline: str | None = None
    elevation_gain_m: int | None = None
    elevation_loss_m: int | None = None
    max_altitude_m: int | None = None
    surface_type: str = ""
    start_datetime: datetime | None = None
    cutoff_minutes: int | None = None
    aid_stations_count: int | None = None
    itra_points: int | None = None
    utmb_index_category: str = ""
    max_participants: int | None = None
    spots_remaining: int | None = None
    is_youth: bool = False
    min_age: int | None = None
    is_active: bool = True
    gpx_url: str | None = None
    course_map_url: str | None = None
    results_url: str | None = None

    def clean(self) -> None:
        """Drop the addresses that a browser must not open."""
        self.gpx_url = web_link(self.gpx_url)
        self.course_map_url = web_link(self.course_map_url)
        self.results_url = web_link(self.results_url)


class Window(BaseModel):
    """One price phase, of one distance or of all of them."""

    id: UUID
    race_distance_id: UUID | None = None
    phase_name: str = ""
    opens_at: datetime
    closes_at: datetime
    price_eur: Decimal
    federated_price_cents: int | None = None
    insurance_cents: int | None = None
