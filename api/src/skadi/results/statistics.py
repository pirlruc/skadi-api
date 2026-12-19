"""Numbers that follow from results. Nothing here reads the database."""

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date
from uuid import UUID

from pydantic import BaseModel

# Official length of the road distances, and how far a race may be from it.
_STANDARD = (("5K", 5.0), ("10K", 10.0), ("HM", 21.0975), ("M", 42.195))
_TOLERANCE = 0.011


@dataclass(frozen=True)
class Performance:
    """A confirmed result with what the statistics need."""

    user_id: UUID
    alias: str
    race_id: UUID
    race_name: str
    day: date
    event_type: str
    km: float
    gain_m: int
    outcome: str
    seconds: int | None
    ranks: tuple[int | None, int | None, int | None]


class AthleteTotals(BaseModel):
    """The sums of one athlete."""

    user_id: UUID
    alias: str
    finished: int
    km: float
    gain_m: int
    seconds: int
    # Average over road races, in seconds for each kilometre.
    road_pace: float | None
    overall_podiums: int
    gender_podiums: int
    category_podiums: int
    # Share of started races without a finish.
    dnf_rate: float


class Best(BaseModel):
    """A personal best on the road."""

    user_id: UUID
    alias: str
    distance: str
    seconds: int
    race_id: UUID
    race_name: str
    day: date


def _podiums(done: list[Performance], which: int) -> int:
    """Count the ranks from 1 to 3 in one of the three lists."""
    ranks = [item.ranks[which] for item in done]
    return sum(rank is not None and rank <= 3 for rank in ranks)


def _road_pace(done: list[Performance]) -> float | None:
    """Return the average seconds for each kilometre over road races."""
    road = [item for item in done if item.event_type == "road"]
    km = sum(item.km for item in road)
    return sum(item.seconds or 0 for item in road) / km if km else None


def _total(user_id: UUID, alias: str, started: list[Performance]) -> AthleteTotals:
    """Add up the started races of one athlete."""
    done = [item for item in started if item.outcome == "finished"]
    return AthleteTotals(
        user_id=user_id,
        alias=alias,
        finished=len(done),
        km=round(sum(item.km for item in done), 1),
        gain_m=sum(item.gain_m for item in done),
        seconds=sum(item.seconds or 0 for item in done),
        road_pace=_road_pace(done),
        overall_podiums=_podiums(done, 0),
        gender_podiums=_podiums(done, 1),
        category_podiums=_podiums(done, 2),
        dnf_rate=1 - len(done) / len(started) if started else 0,
    )


def totals(items: list[Performance]) -> list[AthleteTotals]:
    """Add up each athlete, most kilometres first."""
    started: dict[tuple[UUID, str], list[Performance]] = {}
    for item in items:
        races = started.setdefault((item.user_id, item.alias), [])
        if item.outcome != "dns":
            races.append(item)
    found = [_total(user_id, alias, races) for (user_id, alias), races in started.items()]
    return sorted(found, key=lambda item: (-item.km, item.alias))


def standard_distance(km: float) -> str | None:
    """Name the official road distance."""
    near = (name for name, length in _STANDARD if abs(km - length) <= length * _TOLERANCE)
    return next(near, None)


def bests(items: Iterable[Performance]) -> list[Best]:
    """Find the fastest road race of each athlete for each official distance."""
    fastest: dict[tuple[UUID, str], Best] = {}
    for item in items:
        name = standard_distance(item.km) if item.event_type == "road" else None
        if name is None or item.seconds is None:
            continue
        known = fastest.get((item.user_id, name))
        if known is None or item.seconds < known.seconds:
            fastest[item.user_id, name] = Best(
                user_id=item.user_id,
                alias=item.alias,
                distance=name,
                seconds=item.seconds,
                race_id=item.race_id,
                race_name=item.race_name,
                day=item.day,
            )
    return sorted(fastest.values(), key=lambda best: (best.distance, best.seconds))
