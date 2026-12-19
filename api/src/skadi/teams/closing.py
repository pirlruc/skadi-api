"""Leave a team without leaving it without an admin."""

from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from skadi.deps import Context
from skadi.errors import ApiError
from skadi.teams.models import Membership, Team
from skadi.teams.queries import lock_team, members_with
from skadi.vault.team_keys import member_left


def require_other_admin(db: Session, team_id: UUID, user_id: UUID) -> None:
    """Refuse a change that takes the last admin away. The caller holds the team lock."""
    if all(row.user_id == user_id for row in members_with(db, team_id, "admin")):
        raise ApiError(409, "last_admin", "A equipa precisa de outro administrador primeiro.")


def leave_everything(app: Context, db: Session, user_id: UUID) -> None:
    """Prepare the deletion of an account. A team without other members is deleted."""
    teams = db.scalars(select(Membership.team_id).where(Membership.user_id == user_id))
    for team_id in sorted(teams):
        lock_team(db, team_id)
        if len(members_with(db, team_id)) == 1:
            db.delete(db.get_one(Team, team_id))
        else:
            require_other_admin(db, team_id, user_id)
            own = db.get_one(Membership, (team_id, user_id))
            member_left(app, db, team_id, user_id, own.role)
