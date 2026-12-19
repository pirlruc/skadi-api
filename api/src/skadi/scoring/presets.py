"""Starting points for the four kinds of team. Each one adds up to 100 points."""

from skadi.scoring.rules import (
    Attendance,
    Bracket,
    Criterion,
    Interest,
    Price,
    Proximity,
    Quality,
    Reputation,
    Scoring,
    Variety,
)

_NATIONAL_TRAIL = {
    "fpa_national_trail": 1.0,
    "fpa_national_trail_ultra": 1.0,
    "fpa_national_trail_ultra_endurance": 1.0,
    "atrp_national_trail": 1.0,
    "atrp_national_trail_ultra": 1.0,
    "atrp_national_trail_ultra_endurance": 1.0,
}
_NATIONAL_ROAD = {
    "fpa_national_road": 1.0,
    "fpa_national_half_marathon": 1.0,
    "fpa_national_marathon": 1.0,
    "fpa_national_cross_country": 1.0,
}
_REGIONAL = {"regional_championship": 0.6, "regional_circuit": 0.5}
_TRAIL_MARKS = {"ATRP": 0.4, "UTMB_Index": 0.4, "ITRA": 0.3, "itra_points": 0.2}
_ROAD_MARKS = {"FPA_certified": 0.5, "World_Athletics": 0.4, "flat": 0.3, "pacers": 0.2}


def _proximity(weight: float) -> Proximity:
    """Nearby races first. An island is a flight away."""
    steps = ((30, 1.0), (60, 0.85), (120, 0.6), (250, 0.3))
    return Proximity(
        id="proximity",
        label="Proximidade",
        weight=weight,
        brackets=[Bracket(km=km, score=score) for km, score in steps],
        beyond=0.05,
    )


def _reputation(label: str, weight: float, points: dict[str, float]) -> Reputation:
    """Give points for championships and certificates."""
    return Reputation(id="reputation", label=label, weight=weight, points=points)


def _variety(weight: float, *groups: str) -> Variety:
    """Prefer races where athletes of every level find a distance."""
    steps = [0.3, 0.6, 0.85, 1.0]
    return Variety(id="variety", label="Distâncias", weight=weight, groups=[*groups], steps=steps)


def _quality(weight: float) -> Quality:
    """Blend opinions, age, documents, and services."""
    return Quality(id="quality", label="Qualidade", weight=weight)


def _attendance(weight: float) -> Attendance:
    """Prefer races that the team knows."""
    return Attendance(id="attendance", label="Presenças", weight=weight)


_TRAIL_GROUPS = ("walk", "trail_short", "trail_long", "ultra", "youth")
_ROAD_GROUPS = ("5k", "10k", "half_marathon", "marathon", "walk")


def _priced_interest(weight: float) -> Interest:
    """Votes and priority, and also the price."""
    return Interest(
        id="interest",
        label="Interesse da equipa",
        weight=weight,
        votes=0.4,
        spacing=0.2,
        priority=0.2,
        price=0.2,
    )


def _trail() -> list[Criterion]:
    """Criteria of a trail running team."""
    return [
        _proximity(35),
        _reputation("Competitivo", 20, _NATIONAL_TRAIL | _REGIONAL | _TRAIL_MARKS),
        _variety(15, *_TRAIL_GROUPS),
        _quality(10),
        Interest(id="interest", label="Interesse da equipa", weight=10),
        _attendance(10),
    ]


def _road() -> list[Criterion]:
    """Criteria of a road running team."""
    return [
        _proximity(30),
        _reputation("Certificação e recordes", 25, _NATIONAL_ROAD | _REGIONAL | _ROAD_MARKS),
        _variety(15, *_ROAD_GROUPS),
        _quality(10),
        _priced_interest(10),
        _attendance(10),
    ]


def _mixed() -> list[Criterion]:
    """Criteria of a club with road and trail."""
    points = _NATIONAL_TRAIL | _NATIONAL_ROAD | _REGIONAL | _TRAIL_MARKS | _ROAD_MARKS
    return [
        _proximity(30),
        _reputation("Competitivo", 20, points),
        _variety(15, *dict.fromkeys(_ROAD_GROUPS + _TRAIL_GROUPS)),
        _quality(10),
        _priced_interest(15),
        _attendance(10),
    ]


def _youth() -> list[Criterion]:
    """Criteria of a youth, athletics, or cross-country team."""
    points = _NATIONAL_ROAD | _REGIONAL | {"youth": 0.6, "FPA_certified": 0.3}
    return [
        _proximity(35),
        _reputation("Escalões jovens e campeonatos", 25, points),
        Price(id="price", label="Custo", weight=15),
        _quality(10),
        Interest(id="interest", label="Interesse da equipa", weight=10),
        _attendance(5),
    ]


def presets() -> list[Scoring]:
    """Return every preset. The first one is the default."""
    return [
        Scoring(preset="trail", criteria=_trail()),
        Scoring(preset="road", criteria=_road()),
        Scoring(preset="mixed", criteria=_mixed()),
        Scoring(preset="youth", criteria=_youth()),
    ]
