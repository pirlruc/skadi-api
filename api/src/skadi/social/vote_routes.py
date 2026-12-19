"""Routes of votes."""

from collections import defaultdict
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter
from pydantic import BaseModel, Field
from sqlalchemy import select

from skadi.catalog.queries import get_race
from skadi.deps import Db
from skadi.fields import Body
from skadi.social.models import Vote
from skadi.teams.access import Member

router = APIRouter(prefix="/api/v1/teams/{team_id}", tags=["social"])


class VoteBody(Body):
    """0 no, 1 maybe, 2 yes. Empty takes the vote back."""

    value: Annotated[int, Field(ge=0, le=2)] | None


class Votes(BaseModel):
    """The votes about one race."""

    race_id: UUID
    yes: int
    maybe: int
    no: int
    mine: int | None


@router.get("/votes")
def votes(access: Member, db: Db) -> list[Votes]:
    """List the races with votes."""
    by_race: defaultdict[UUID, dict[UUID, int]] = defaultdict(dict)
    for row in db.scalars(select(Vote).where(Vote.team_id == access.team.id)):
        by_race[row.race_id][row.user_id] = row.value
    return [_count(race_id, given, access.user.id) for race_id, given in by_race.items()]


def _count(race_id: UUID, given: dict[UUID, int], user_id: UUID) -> Votes:
    """Count the votes about one race."""
    values = list(given.values())
    return Votes(
        race_id=race_id,
        yes=values.count(2),
        maybe=values.count(1),
        no=values.count(0),
        mine=given.get(user_id),
    )


@router.put("/races/{race_id}/vote", status_code=204)
def vote(race_id: UUID, body: VoteBody, access: Member, db: Db) -> None:
    """Vote, change the vote, or take it back."""
    get_race(db, access.team.id, race_id)
    own = db.get(Vote, (access.team.id, race_id, access.user.id))
    if body.value is not None:
        db.merge(
            Vote(team_id=access.team.id, race_id=race_id, user_id=access.user.id, value=body.value)
        )
    elif own is not None:
        db.delete(own)
    db.commit()
