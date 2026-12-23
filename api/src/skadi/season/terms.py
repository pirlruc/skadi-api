"""What a team can decide about a race."""

from datetime import UTC, datetime, timedelta
from typing import Annotated
from uuid import UUID

from pydantic import AwareDatetime, Field

from skadi.catalog.models import Race
from skadi.errors import ApiError
from skadi.fields import Body
from skadi.season.models import TeamRace
from skadi.season.views import Stage, Subsidy

Opinion = Annotated[int, Field(ge=-2, le=2)]


class TermsBody(Body):
    """What the team decides about a race."""

    stage: Stage = "selected"
    deadline: AwareDatetime | None = None
    distance_ids: Annotated[list[UUID], Field(max_length=30)] = []
    subsidy_kind: Subsidy = "none"
    subsidy_value: Annotated[int, Field(ge=0, le=1_000_000)] = 0
    priority: Opinion = 0
    quality: Opinion = 0
    notes: Annotated[str, Field(max_length=2000)] = ""


def check_terms(body: TermsBody, race: Race) -> None:
    """Refuse terms that make no sense for the race."""
    if any(race.facts.distance(ident) is None for ident in body.distance_ids):
        raise ApiError(422, "unknown_distance", "Esta prova não tem essa distância.")
    if body.subsidy_kind == "percent" and body.subsidy_value > 100:
        raise ApiError(422, "invalid_percent", "A percentagem vai de 0 a 100.")
    end = datetime.combine(race.start_date + timedelta(days=1), datetime.min.time(), UTC)
    if body.deadline is not None and body.deadline > end:
        raise ApiError(422, "late_deadline", "O prazo tem de ser antes da prova.")


def apply_terms(body: TermsBody, entry: TeamRace) -> None:
    """Write the terms."""
    entry.stage, entry.deadline = body.stage, body.deadline
    entry.distance_ids, entry.notes = body.distance_ids, body.notes
    entry.subsidy_kind, entry.subsidy_value = body.subsidy_kind, body.subsidy_value
    entry.priority, entry.quality = body.priority, body.quality
