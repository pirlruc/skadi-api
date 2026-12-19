"""What the API shows of a race."""

from datetime import date, datetime
from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel

from skadi.catalog.facts import Facts
from skadi.catalog.models import Race


class CardDistance(BaseModel):
    """A distance in a list."""

    id: UUID
    name: str
    distance_km: float
    distance_bucket: str
    elevation_gain_m: int | None
    is_youth: bool


class RaceCard(BaseModel):
    """A race in a list. A client filters and sorts the whole list itself."""

    id: UUID
    custom: bool
    name: str
    event_type: str
    sub_discipline: str
    region: str
    district: str
    municipality: str
    latitude: float | None
    longitude: float | None
    start_date: date
    start_time: str | None
    status: str
    series_key: str
    certifications: list[str]
    competitions: list[str]
    distances: list[CardDistance]
    # Earliest opening, latest closing, and lowest price of every phase.
    opens_at: datetime | None
    closes_at: datetime | None
    price_from_eur: Decimal | None


class RaceView(BaseModel):
    """A race with everything that is known about it."""

    id: UUID
    custom: bool
    withdrawn: bool
    updated_at: datetime
    facts: Facts


def card(race: Race) -> RaceCard:
    """Shorten a race for a list."""
    facts = race.facts
    phases = facts.enrollment_windows
    return RaceCard(
        id=race.id,
        custom=race.team_id is not None,
        name=facts.name,
        event_type=facts.event_type,
        sub_discipline=facts.sub_discipline,
        region=facts.region,
        district=facts.district,
        municipality=facts.municipality,
        latitude=facts.latitude,
        longitude=facts.longitude,
        start_date=race.start_date,
        start_time=facts.start_time,
        status=facts.status,
        series_key=race.series_key,
        certifications=facts.certifications,
        competitions=facts.competitions,
        distances=[
            CardDistance(
                id=item.id,
                name=item.name,
                distance_km=item.distance_km,
                distance_bucket=item.distance_bucket,
                elevation_gain_m=item.elevation_gain_m,
                is_youth=item.is_youth,
            )
            for item in facts.active_distances()
        ],
        opens_at=min((phase.opens_at for phase in phases), default=None),
        closes_at=max((phase.closes_at for phase in phases), default=None),
        price_from_eur=min((phase.price_eur for phase in phases), default=None),
    )


def view(race: Race) -> RaceView:
    """Show a whole race."""
    return RaceView(
        id=race.id,
        custom=race.team_id is not None,
        withdrawn=race.withdrawn,
        updated_at=race.updated_at,
        facts=race.facts,
    )
