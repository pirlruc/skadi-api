"""Routes of invitations."""

from datetime import datetime
from uuid import UUID

from fastapi import APIRouter
from pydantic import BaseModel
from sqlalchemy import select

from skadi.auth.caller import Caller
from skadi.deps import App, Db
from skadi.errors import not_found
from skadi.fields import Address, Body, Line, Password, Secret
from skadi.teams import invitations
from skadi.teams.access import Admin
from skadi.teams.models import Invitation, Team
from skadi.teams.queries import Role, TeamSummary

router = APIRouter(prefix="/api/v1", tags=["teams"])


class InvitationBody(Body):
    """Who to invite."""

    email: Address
    role: Role = "athlete"


class InvitationView(BaseModel):
    """An open invitation."""

    id: UUID
    email: str
    role: str
    expires_at: datetime


class InvitationToken(Body):
    """The token of an invitation link."""

    token: Secret


class InvitedAccount(Body):
    """An account for an invited address that has none."""

    token: Secret
    alias: Line
    password: Password


class InvitationPreview(BaseModel):
    """What an invited person sees before accepting."""

    team: str
    email: str
    role: str


@router.post("/teams/{team_id}/invitations", status_code=201)
def create_invitation(body: InvitationBody, access: Admin, app: App, db: Db) -> InvitationView:
    """Invite somebody by mail."""
    row = invitations.invite(app, db, access.team.id, body.email, body.role)
    db.commit()
    return _invitation(row)


def _invitation(row: Invitation) -> InvitationView:
    """Describe an open invitation to an admin."""
    return InvitationView(id=row.id, email=row.email, role=row.role, expires_at=row.expires_at)


@router.get("/teams/{team_id}/invitations")
def list_invitations(access: Admin, app: App, db: Db) -> list[InvitationView]:
    """List the open invitations."""
    rows = db.scalars(
        select(Invitation)
        .where(Invitation.team_id == access.team.id, Invitation.expires_at > app.now())
        .order_by(Invitation.email)
    )
    return [_invitation(row) for row in rows]


@router.delete("/teams/{team_id}/invitations/{invitation_id}", status_code=204)
def revoke_invitation(invitation_id: UUID, access: Admin, db: Db) -> None:
    """Revoke an invitation. Its link stops working."""
    row = db.get(Invitation, invitation_id)
    if row is None or row.team_id != access.team.id:
        raise not_found()
    db.delete(row)
    db.commit()


@router.post("/invitations/preview")
def preview_invitation(body: InvitationToken, app: App, db: Db) -> InvitationPreview:
    """Describe an invitation to the person who has its link."""
    row = invitations.open_invitation(app, db, body.token)
    team = db.get_one(Team, row.team_id)
    return InvitationPreview(team=team.name, email=row.email, role=row.role)


@router.post("/invitations/accept")
def accept_invitation(body: InvitationToken, caller: Caller, app: App, db: Db) -> TeamSummary:
    """Join a team with the signed-in account."""
    row = invitations.open_invitation(app, db, body.token)
    team = db.get_one(Team, row.team_id)
    result = TeamSummary(id=team.id, name=team.name, role=row.role)
    invitations.join(app, db, row, caller.user)
    db.commit()
    return result


@router.post("/invitations/register", status_code=204)
def register_invited(body: InvitedAccount, app: App, db: Db) -> None:
    """Create an account from an invitation. The person signs in afterwards."""
    row = invitations.open_invitation(app, db, body.token)
    invitations.join_as_new(app, db, row, body.alias, body.password)
    db.commit()
