"""Routes of the score."""

from datetime import date
from uuid import UUID

from fastapi import APIRouter
from pydantic import BaseModel
from sqlalchemy import select

from skadi.auth.caller import Caller
from skadi.catalog.models import Race
from skadi.catalog.queries import races_between
from skadi.deps import App, Db
from skadi.errors import ApiError
from skadi.paging import Paging, cut
from skadi.scoring.models import TeamScoring
from skadi.scoring.opinions import Opinions
from skadi.scoring.place import home_km
from skadi.scoring.presets import presets
from skadi.scoring.rules import Scoring
from skadi.scoring.signals import Subject
from skadi.scoring.totals import Score, score
from skadi.teams.access import Admin, Member
from skadi.teams.models import Team

router = APIRouter(prefix="/api/v1", tags=["scoring"])


class Ranked(BaseModel):
    """The score of a race, best first."""

    race_id: UUID
    home_km: float | None
    stage: str | None
    score: Score


class Ranking(BaseModel):
    """The settings and the scores that follow from them."""

    scoring: Scoring
    items: list[Ranked]
    # Where the next page starts, or nothing on the last page.
    next_cursor: str | None = None


def _scoring(db: Db, team_id: UUID) -> Scoring:
    """Return the settings of a team."""
    row = db.get(TeamScoring, team_id)
    return Scoring.model_validate_json(row.document) if row else presets()[0]


@router.get("/scoring/presets")
def list_presets(_caller: Caller) -> list[Scoring]:
    """List the starting points."""
    return presets()


@router.get("/teams/{team_id}/scoring")
def get_scoring(access: Member, db: Db) -> Scoring:
    """Return how the team ranks races."""
    return _scoring(db, access.team.id)


@router.put("/teams/{team_id}/scoring")
def put_scoring(body: Scoring, access: Admin, db: Db) -> Scoring:
    """Change how the team ranks races."""
    if len({rule.id for rule in body.criteria}) != len(body.criteria):
        raise ApiError(422, "repeated_criterion", "Há dois critérios com o mesmo nome.")
    db.merge(TeamScoring(team_id=access.team.id, document=body.model_dump_json()))
    db.commit()
    return body


def _rank(app: App, db: Db, team: Team, scoring: Scoring, races: list[Race]) -> list[Ranked]:
    """Score races with the settings of the request."""
    opinions = Opinions(db, team.id, app.now().date())
    chosen = opinions.chosen()
    selected = db.scalars(select(Race).where(Race.id.in_(chosen)))
    busy = {race.id: race.start_date for race in selected}
    items = []
    for race in races:
        facts = race.facts
        subject = Subject(
            facts=facts,
            home=(team.home_lat, team.home_lon),
            opinion=opinions.about(race, facts.organizer_slug),
            busy=frozenset(day for race_id, day in busy.items() if race_id != race.id),
        )
        km = home_km(subject)
        items.append(
            Ranked(
                race_id=race.id,
                home_km=None if km is None else round(km, 1),
                stage=opinions.stage(race.id),
                score=score(scoring, subject),
            )
        )
    return sorted(items, key=lambda item: -item.score.total)


@router.get("/teams/{team_id}/ranking")
def ranking(
    access: Member,
    app: App,
    db: Db,
    paging: Paging,
    first: date | None = None,
    last: date | None = None,
) -> Ranking:
    """Score the races from today on, or of a period, a page at a time."""
    begin = first or app.now().date()
    races = races_between(db, access.team.id, begin, last)
    scoring = _scoring(db, access.team.id)
    ranked = _rank(app, db, access.team, scoring, races)
    page, after = cut(ranked, paging)
    return Ranking(scoring=scoring, items=page, next_cursor=after)


@router.post("/teams/{team_id}/ranking/preview")
def preview(body: Scoring, access: Admin, app: App, db: Db, paging: Paging) -> Ranking:
    """Score the coming races with settings that are not saved, a page at a time."""
    races = races_between(db, access.team.id, app.now().date(), None)
    page, after = cut(_rank(app, db, access.team, body, races), paging)
    return Ranking(scoring=body, items=page, next_cursor=after)
