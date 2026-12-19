"""What is known about a race, in the words of the sports-scraper API."""

from datetime import date
from uuid import UUID

from pydantic import BaseModel, Field

from skadi.catalog.distances import Distance, Window, web_link
from skadi.catalog.logistics import Logistics


class Facts(BaseModel):
    """Everything about a race that does not depend on the team or the time of day."""

    name: str
    event_type: str
    sub_discipline: str = ""
    region: str = "mainland"
    district: str = ""
    municipality: str = ""
    latitude: float | None = None
    longitude: float | None = None
    coords_precision: str = "none"
    start_date: date
    start_time: str | None = None
    status: str = "upcoming"
    series_key: str
    edition_number: int | None = None
    organizer_slug: str | None = None
    certifications: list[str] = Field(default_factory=list)
    competitions: list[str] = Field(default_factory=list)
    timing_provider: str | None = None
    has_chip_timing: bool | None = None
    has_pacers: bool | None = None
    registration_url: str | None = None
    official_url: str | None = None
    results_url: str | None = None
    regulamento_url: str | None = None
    guia_do_atleta_url: str | None = None
    news_url: str | None = None
    distances: list[Distance] = Field(default_factory=list)
    enrollment_windows: list[Window] = Field(default_factory=list)
    logistics: Logistics = Field(default_factory=Logistics)

    def clean(self) -> None:
        """Drop the addresses that a browser must not open."""
        self.registration_url = web_link(self.registration_url)
        self.official_url = web_link(self.official_url)
        self.results_url = web_link(self.results_url)
        self.regulamento_url = web_link(self.regulamento_url)
        self.guia_do_atleta_url = web_link(self.guia_do_atleta_url)
        self.news_url = web_link(self.news_url)
        for distance in self.distances:
            distance.clean()

    def active_distances(self) -> list[Distance]:
        """List the distances that the organizer still offers, shortest first."""
        active = [distance for distance in self.distances if distance.is_active]
        return sorted(active, key=lambda distance: distance.distance_km)

    def distance(self, distance_id: UUID) -> Distance | None:
        """Find a distance, also one that was withdrawn."""
        return next((item for item in self.distances if item.id == distance_id), None)
