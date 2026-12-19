"""Routes of teams, members, and invitations."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter
from pydantic import BaseModel, Field

from skadi.auth.caller import Caller
from skadi.deps import App, Db
from skadi.fields import Body, Line
from skadi.teams.access import Admin, Member
from skadi.teams.models import Membership, Team

router = APIRouter(prefix="/api/v1", tags=["teams"])


Latitude = Annotated[float, Field(ge=-90, le=90)]


Longitude = Annotated[float, Field(ge=-180, le=180)]


class TeamBody(Body):
    """Name of a team and the place it measures distances from."""

    name: Line
    home_label: Line = "Lisboa"
    home_lat: Latitude = 38.7223
    home_lon: Longitude = -9.1393


class TeamView(BaseModel):
    """A team as its members see it."""

    id: UUID
    name: str
    home_label: str
    home_lat: float
    home_lon: float
    role: str


def _view(team: Team, role: str) -> TeamView:
    """Describe a team."""
    return TeamView(
        id=team.id,
        name=team.name,
        home_label=team.home_label,
        home_lat=team.home_lat,
        home_lon=team.home_lon,
        role=role,
    )


@router.post("/teams", status_code=201)
def create_team(body: TeamBody, caller: Caller, app: App, db: Db) -> TeamView:
    """Create a team with the caller as its admin."""
    now = app.now()
    team = Team(
        name=body.name,
        home_label=body.home_label,
        home_lat=body.home_lat,
        home_lon=body.home_lon,
        created_at=now,
    )
    db.add(team)
    db.flush()
    db.add(Membership(team_id=team.id, user_id=caller.user.id, role="admin", joined_at=now))
    db.commit()
    return _view(team, "admin")


@router.get("/teams/{team_id}")
def get_team(access: Member) -> TeamView:
    """Return a team."""
    return _view(access.team, access.role)


@router.put("/teams/{team_id}")
def change_team(body: TeamBody, access: Admin, db: Db) -> TeamView:
    """Change the name or the home of a team."""
    team = access.team
    team.name, team.home_label = body.name, body.home_label
    team.home_lat, team.home_lon = body.home_lat, body.home_lon
    db.commit()
    return _view(team, access.role)
