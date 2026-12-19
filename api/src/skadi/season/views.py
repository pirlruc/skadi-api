"""What the API shows of a season."""

from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel

from skadi.auth.models import User
from skadi.catalog.facts import Facts
from skadi.catalog.views import RaceCard
from skadi.season.ledger import athlete_share
from skadi.season.models import Enrollment, TeamRace
from skadi.season.pricing import Quote, quote
from skadi.vault.sharing import Sharing

type Stage = Literal["candidate", "selected", "dropped"]
type Subsidy = Literal["none", "percent", "cap"]
type Status = Literal["interested", "approved", "enrolled", "confirmed", "cancelled"]
type Payment = Literal["pending", "paid_by_team", "reimbursed", "paid_by_athlete"]


class Terms(BaseModel):
    """What the team decided about a race."""

    stage: str
    deadline: datetime | None
    distance_ids: list[UUID]
    subsidy_kind: str
    subsidy_value: int
    priority: int
    quality: int
    notes: str


class EnrollmentView(BaseModel):
    """An enrollment with its costs. Only admins and the athlete see it."""

    id: UUID
    user_id: UUID
    alias: str
    distance_id: UUID | None
    distance_name: str
    federated: bool
    status: str
    bib: str | None
    tier_name: str
    quoted_price_cents: int | None
    actual_price_cents: int | None
    team_share_cents: int
    athlete_share_cents: int
    payment: str
    # The price today, to compare with the kept one.
    today: Quote | None
    # `ready`, `awaiting_approval`, or `missing`, with the shared or requested fields.
    data: str
    data_fields: list[str]
    data_until: datetime | None


class Runner(BaseModel):
    """Somebody of the team who goes to a race."""

    user_id: UUID
    alias: str
    distance_id: UUID | None
    distance_name: str
    status: str


class SeasonCard(BaseModel):
    """A race of the season in a list."""

    race: RaceCard
    terms: Terms
    going: int
    mine: EnrollmentView | None


class SeasonRace(BaseModel):
    """A race of the season with everybody who goes."""

    race_id: UUID
    terms: Terms
    runners: list[Runner]
    mine: EnrollmentView | None


def terms(entry: TeamRace) -> Terms:
    """Show the decision of a team."""
    return Terms(
        stage=entry.stage,
        deadline=entry.deadline,
        distance_ids=entry.distance_ids,
        subsidy_kind=entry.subsidy_kind,
        subsidy_value=entry.subsidy_value,
        priority=entry.priority,
        quality=entry.quality,
        notes=entry.notes,
    )


def enrollment_view(
    row: Enrollment, user: User, facts: Facts, now: datetime, sharing: dict[UUID, Sharing]
) -> EnrollmentView:
    """Show an enrollment."""
    shared = sharing.get(row.id, Sharing())
    return EnrollmentView(
        id=row.id,
        user_id=user.id,
        alias=user.alias,
        distance_id=row.distance_id,
        distance_name=row.distance_name,
        federated=row.federated,
        status=row.status,
        bib=row.bib,
        tier_name=row.tier_name,
        quoted_price_cents=row.quoted_price_cents,
        actual_price_cents=row.actual_price_cents,
        team_share_cents=row.team_share_cents,
        athlete_share_cents=athlete_share(row),
        payment=row.payment,
        today=quote(facts, row.distance_id, now, row.federated),
        data=shared.state,
        data_fields=shared.fields,
        data_until=shared.expires_at,
    )


def runner(row: Enrollment, user: User) -> Runner:
    """Show a person in the list of who goes."""
    return Runner(
        user_id=user.id,
        alias=user.alias,
        distance_id=row.distance_id,
        distance_name=row.distance_name,
        status=row.status,
    )
