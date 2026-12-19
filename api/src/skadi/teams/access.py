"""Which team a request is about, and what the caller may do there."""

from dataclasses import dataclass
from typing import Annotated
from uuid import UUID

from fastapi import Depends

from skadi.auth.caller import Caller
from skadi.auth.models import User
from skadi.deps import Db
from skadi.errors import ApiError, not_found
from skadi.teams.models import Membership, Team


@dataclass(frozen=True)
class Access:
    """A member of the team in the path."""

    team: Team
    user: User
    role: str


def get_member(team_id: UUID, caller: Caller, db: Db) -> Access:
    """Let members in. For everybody else the team does not exist."""
    own = db.get(Membership, (team_id, caller.user.id))
    team = db.get(Team, team_id) if own else None
    if own is None or team is None:
        raise not_found()
    return Access(team, caller.user, own.role)


Member = Annotated[Access, Depends(get_member)]


def get_admin(access: Member) -> Access:
    """Let admins in."""
    if access.role != "admin":
        raise ApiError(403, "admin_only", "Só os administradores podem fazer isto.")
    return access


Admin = Annotated[Access, Depends(get_admin)]
