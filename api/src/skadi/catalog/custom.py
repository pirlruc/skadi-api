"""Turn the body of a custom race into the shape of the calendar."""

from uuid import UUID, uuid4

from skadi.catalog.custom_body import CustomDistance, CustomPhase, CustomRace
from skadi.catalog.distances import Distance, Window
from skadi.catalog.facts import Facts
from skadi.catalog.names import series_name

_BUCKETS = (
    (4.5, 5.5, "5k"),
    (9.5, 10.5, "10k"),
    (14.5, 15.5, "15k"),
    (21.0, 21.3, "half_marathon"),
    (42.0, 42.4, "marathon"),
)


def _bucket(kilometres: float) -> str:
    """Name the standard road distance, if it is one."""
    return next((name for low, high, name in _BUCKETS if low <= kilometres <= high), "")


def _distance(item: CustomDistance, known: set[UUID], kind: str) -> Distance:
    """Complete a distance. An id of another race is replaced."""
    return Distance(
        id=item.id if item.id in known and item.id else uuid4(),
        name=item.name,
        distance_km=item.distance_km,
        distance_bucket=_bucket(item.distance_km) if kind == "road" else "",
        sub_discipline=kind,
        elevation_gain_m=item.elevation_gain_m,
        elevation_loss_m=item.elevation_loss_m,
        start_datetime=item.start_datetime,
        is_youth=item.is_youth,
        gpx_url=item.gpx_url,
    )


def _window(phase: CustomPhase) -> Window:
    """Complete a price phase."""
    return Window(
        id=uuid4(),
        phase_name=phase.phase_name,
        opens_at=phase.opens_at,
        closes_at=phase.closes_at,
        price_eur=phase.price_eur,
    )


def to_facts(body: CustomRace, before: Facts | None = None) -> Facts:
    """Build the facts. Distances that were removed stay as withdrawn."""
    old = before.distances if before else []
    current = [
        _distance(item, {item.id for item in old}, body.event_type) for item in body.distances
    ]
    kept = {item.id for item in current}
    gone = [item.model_copy(update={"is_active": False}) for item in old if item.id not in kept]
    return Facts(
        name=body.name,
        event_type=body.event_type,
        sub_discipline=body.event_type,
        district=body.district,
        municipality=body.municipality,
        latitude=body.latitude,
        longitude=body.longitude,
        coords_precision="none" if body.latitude is None else "exact",
        start_date=body.start_date,
        start_time=body.start_time.isoformat("minutes") if body.start_time else None,
        status=body.status,
        series_key=series_name(body.name),
        registration_url=body.registration_url,
        official_url=body.official_url,
        results_url=body.results_url,
        regulamento_url=body.regulamento_url,
        guia_do_atleta_url=body.guia_do_atleta_url,
        distances=current + gone,
        enrollment_windows=[_window(phase) for phase in body.phases],
    )
