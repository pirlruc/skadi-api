"""Routes of the race catalog."""

from datetime import date, datetime
from uuid import UUID

from fastapi import APIRouter, Response
from pydantic import BaseModel
from sqlalchemy import select

from skadi.catalog.client import SourceDown, SourceMissing
from skadi.catalog.custom import to_facts
from skadi.catalog.custom_body import CustomRace
from skadi.catalog.models import Race, RaceChange
from skadi.catalog.queries import get_race, own_race, races_between
from skadi.catalog.source import Elevation, read_elevation
from skadi.catalog.views import RaceCard, RaceView, card, view
from skadi.deps import App, Db
from skadi.errors import ApiError, not_found
from skadi.paging import NEXT_HEADER, Paging, cut
from skadi.results.models import Result
from skadi.season.queries import find_entry
from skadi.teams.access import Admin, Member

router = APIRouter(prefix="/api/v1/teams/{team_id}/races", tags=["races"])


class ChangeView(BaseModel):
    """Something that changed in a race."""

    kind: str
    old_value: str
    new_value: str
    detected_at: datetime


@router.get("", responses={200: {"headers": NEXT_HEADER}})
def list_races(
    access: Member,
    app: App,
    db: Db,
    response: Response,
    paging: Paging,
    first: date | None = None,
    last: date | None = None,
) -> list[RaceCard]:
    """List the races from today on, or of a period, a page at a time."""
    begin = first or app.now().date()
    races = races_between(db, access.team.id, begin, last)
    page, after = cut(races, paging)
    if after is not None:
        response.headers["x-next-cursor"] = after
    return [card(race) for race in page]


@router.post("", status_code=201)
def add_race(body: CustomRace, access: Admin, app: App, db: Db) -> RaceView:
    """Add a race that the calendar does not have."""
    race = Race(team_id=access.team.id, withdrawn=False)
    race.describe(to_facts(body), app.now())
    db.add(race)
    db.commit()
    return view(race)


@router.get("/{race_id}")
def show_race(race_id: UUID, access: Member, db: Db) -> RaceView:
    """Return everything about a race."""
    return view(get_race(db, access.team.id, race_id))


@router.put("/{race_id}")
def change_race(race_id: UUID, body: CustomRace, access: Admin, app: App, db: Db) -> RaceView:
    """Change a race that the team added."""
    race = own_race(db, access.team.id, race_id)
    race.describe(to_facts(body, race.facts), app.now())
    db.commit()
    return view(race)


@router.delete("/{race_id}", status_code=204)
def delete_race(race_id: UUID, access: Admin, db: Db) -> None:
    """Delete a race that the team added and does not use."""
    race = own_race(db, access.team.id, race_id)
    results = db.scalars(select(Result.id).where(Result.race_id == race_id)).first()
    if results is not None or find_entry(db, access.team.id, race_id) is not None:
        raise ApiError(409, "race_in_use", "A prova está na época ou tem resultados.")
    db.delete(race)
    db.commit()


@router.get("/{race_id}/changes")
def race_changes(race_id: UUID, access: Member, db: Db) -> list[ChangeView]:
    """List the latest news of a race."""
    race = get_race(db, access.team.id, race_id)
    rows = db.scalars(
        select(RaceChange)
        .where(RaceChange.race_id == race.id)
        .order_by(RaceChange.detected_at.desc(), RaceChange.id)
        .limit(50)
    )
    return [
        ChangeView(
            kind=row.kind,
            old_value=row.old_value,
            new_value=row.new_value,
            detected_at=row.detected_at,
        )
        for row in rows
    ]


@router.get("/{race_id}/distances/{distance_id}/elevation")
def elevation(race_id: UUID, distance_id: UUID, access: Member, app: App, db: Db) -> Elevation:
    """Return the height profile that the calendar computed from the GPX file."""
    race = get_race(db, access.team.id, race_id)
    if race.team_id is not None or race.facts.distance(distance_id) is None:
        raise not_found()
    db.rollback()
    try:
        return read_elevation(app.fetch, distance_id)
    except SourceMissing as error:
        raise not_found() from error
    except SourceDown as error:
        raise ApiError(
            503, "calendar_down", "O calendário não responde. Tenta mais tarde."
        ) from error
