"""Kinds of distance, and other marks of a race that give points."""

from skadi.catalog.distances import Distance
from skadi.catalog.facts import Facts

_WALKS = ("caminhada", "walk", "marcha")
_HALF, _MARATHON = 21.0975, 42.195
# Metres of climb for each kilometre. Below it a road race is good for a personal best.
_FLAT = 6


def _trail_group(kilometres: float) -> str:
    """Name a trail distance by its length."""
    if kilometres > _MARATHON:
        return "ultra"
    return "trail_long" if kilometres >= _HALF else "trail_short"


def group_of(distance: Distance, event_type: str) -> str:
    """Name the kind of a distance."""
    if distance.is_youth:
        return "youth"
    name = distance.name.casefold()
    if event_type == "walk" or any(word in name for word in _WALKS):
        return "walk"
    if event_type in ("road", "track"):
        return distance.distance_bucket or f"{distance.distance_km:g}k"
    return _trail_group(distance.distance_km)


def _is_flat(facts: Facts) -> bool:
    """Tell whether a road race has a distance that climbs little."""
    climbs = [
        item.elevation_gain_m / item.distance_km
        for item in facts.active_distances()
        if item.elevation_gain_m is not None and item.distance_km > 0
    ]
    return facts.event_type == "road" and bool(climbs) and min(climbs) <= _FLAT


def marks_of(facts: Facts) -> set[str]:
    """List everything that a reputation table can give points for."""
    active = facts.active_distances()
    found = {
        "youth": any(item.is_youth for item in active),
        "itra_points": any(item.itra_points for item in active),
        "pacers": facts.has_pacers is True,
        "flat": _is_flat(facts),
    }
    given = {name for name, present in found.items() if present}
    return {*facts.competitions, *facts.certifications} | given
