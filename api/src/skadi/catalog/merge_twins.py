"""Which distance of the new facts stands for each distance that only the old facts have."""

from uuid import UUID

from skadi.catalog.distances import Distance
from skadi.catalog.facts import Facts
from skadi.catalog.names import fold

_NEAR_KM = 0.5
_NEAR_RATIO = 0.05

type Twins = dict[UUID, UUID | None]


def _twin(item: Distance, new: Facts, names: dict[str, UUID]) -> UUID | None:
    """Find the distance of the new facts that stands for one of the old facts."""
    match = names.get(fold(item.name))
    if match is not None:
        return match
    wide = max(_NEAR_KM, _NEAR_RATIO * item.distance_km)
    near = [
        other
        for other in new.distances
        if other.sub_discipline == item.sub_discipline
        and abs(other.distance_km - item.distance_km) <= wide
    ]
    nearest = min(near, key=lambda other: abs(other.distance_km - item.distance_km), default=None)
    return nearest.id if nearest else None


def twins(old: Facts, new: Facts) -> Twins:
    """Map the distances that only the old facts have to a twin in the new facts, or to nothing."""
    known = {item.id for item in new.distances}
    names = {fold(item.name): item.id for item in reversed(new.distances)}
    return {item.id: _twin(item, new, names) for item in old.distances if item.id not in known}
