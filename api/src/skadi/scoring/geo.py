"""Distances on the surface of the earth."""

from math import asin, cos, radians, sin, sqrt

_EARTH_KM = 6371.0088


def km_between(first: tuple[float, float], second: tuple[float, float]) -> float:
    """Return the great-circle distance between two points in degrees."""
    lat1, lon1, lat2, lon2 = (radians(value) for value in (*first, *second))
    half = sin((lat2 - lat1) / 2) ** 2 + cos(lat1) * cos(lat2) * sin((lon2 - lon1) / 2) ** 2
    return 2 * _EARTH_KM * asin(sqrt(min(half, 1)))
