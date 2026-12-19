"""What a client sends and reads about a result."""

from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, Field

from skadi.auth.models import User
from skadi.errors import ApiError
from skadi.fields import Body
from skadi.results.models import Result

Rank = Annotated[int, Field(ge=1, le=200_000)]


class Entry(Body):
    """One result."""

    distance_name: Annotated[str, Field(max_length=120)] = ""
    distance_km: Annotated[float, Field(gt=0, le=1000)]
    elevation_gain_m: Annotated[int, Field(ge=0, le=30_000)] | None = None
    outcome: Literal["finished", "dnf", "dns"] = "finished"
    seconds: Annotated[int, Field(ge=60, le=1_000_000)] | None = None
    overall_rank: Rank | None = None
    gender_rank: Rank | None = None
    category_rank: Rank | None = None
    category: Annotated[str, Field(max_length=40)] = ""
    finishers: Rank | None = None


class MatchedEntry(Entry):
    """A row of a result list that the browser of an admin matched to an athlete."""

    user_id: UUID
    # True when the admin is sure. Otherwise the athlete is asked.
    confirmed: bool


class ResultView(BaseModel):
    """A result with its athlete."""

    id: UUID
    race_id: UUID
    user_id: UUID
    alias: str
    distance_name: str
    distance_km: float
    elevation_gain_m: int | None
    outcome: str
    seconds: int | None
    overall_rank: int | None
    gender_rank: int | None
    category_rank: int | None
    category: str
    finishers: int | None
    confirmed: bool


def check_entry(entry: Entry) -> None:
    """A time belongs to a finish, and only to a finish."""
    if (entry.outcome == "finished") != (entry.seconds is not None):
        raise ApiError(422, "invalid_time", "O tempo só existe para quem terminou.")


def fill(row: Result, entry: Entry) -> None:
    """Write a result."""
    row.distance_name, row.distance_km = entry.distance_name, entry.distance_km
    row.elevation_gain_m, row.outcome = entry.elevation_gain_m, entry.outcome
    row.seconds, row.finishers = entry.seconds, entry.finishers
    row.overall_rank, row.gender_rank = entry.overall_rank, entry.gender_rank
    row.category_rank, row.category = entry.category_rank, entry.category


def result_view(row: Result, user: User) -> ResultView:
    """Show a result."""
    return ResultView(
        id=row.id,
        race_id=row.race_id,
        user_id=user.id,
        alias=user.alias,
        distance_name=row.distance_name,
        distance_km=row.distance_km,
        elevation_gain_m=row.elevation_gain_m,
        outcome=row.outcome,
        seconds=row.seconds,
        overall_rank=row.overall_rank,
        gender_rank=row.gender_rank,
        category_rank=row.category_rank,
        category=row.category,
        finishers=row.finishers,
        confirmed=row.confirmed,
    )
