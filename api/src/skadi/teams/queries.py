"""Read teams and members."""

from typing import Literal
from uuid import UUID

from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from skadi.teams.models import Membership, Team

type Role = Literal["admin", "athlete"]


class TeamSummary(BaseModel):
    """A team of the signed-in account."""

    id: UUID
    name: str
    role: str


def teams_of(db: Session, user_id: UUID) -> list[TeamSummary]:
    """List the teams of a user."""
    rows = db.execute(
        select(Team, Membership)
        .join(Membership, Membership.team_id == Team.id)
        .where(Membership.user_id == user_id)
        .order_by(Team.name)
    )
    return [TeamSummary(id=team.id, name=team.name, role=own.role) for team, own in rows]


def lock_team(db: Session, team_id: UUID) -> None:
    """Make changes to the members of one team wait for each other."""
    db.execute(select(Team.id).where(Team.id == team_id).with_for_update())


def members_with(db: Session, team_id: UUID, role: Role | None = None) -> list[Membership]:
    """List the memberships of a team, optionally of one role."""
    query = select(Membership).where(Membership.team_id == team_id)
    if role is not None:
        query = query.where(Membership.role == role)
    return list(db.scalars(query))
