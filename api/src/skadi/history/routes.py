"""Routes of the history. The browser reads the CSV or XLSX file and sends the rows."""

from uuid import UUID

from fastapi import APIRouter
from sqlalchemy import select

from skadi.deps import App, Db
from skadi.errors import ApiError, not_found
from skadi.history.lines import (
    Choice,
    Import,
    PastRaceBody,
    PastRaceView,
    fill_line,
    line_view,
)
from skadi.history.matching import known_series
from skadi.history.models import PastRace
from skadi.teams.access import Admin, Member

router = APIRouter(prefix="/api/v1/teams/{team_id}/history", tags=["history"])


@router.get("")
def history(access: Member, db: Db) -> list[PastRaceView]:
    """List the past races, latest first."""
    rows = db.scalars(
        select(PastRace)
        .where(PastRace.team_id == access.team.id)
        .order_by(PastRace.year.desc(), PastRace.name)
    ).all()
    series = [] if all(row.settled for row in rows) else known_series(db, access.team)
    return [line_view(row, series) for row in rows]


@router.post("", status_code=204)
def import_rows(body: Import, access: Admin, app: App, db: Db) -> None:
    """Import past races."""
    known = {
        (row.year, row.name): row
        for row in db.scalars(select(PastRace).where(PastRace.team_id == access.team.id))
    }
    series = known_series(db, access.team)
    for item in body.rows:
        row = known.get((item.year, item.name))
        if row is None:
            row = PastRace(team_id=access.team.id, year=item.year, name=item.name, settled=False)
            known[item.year, item.name] = row
            db.add(row)
        fill_line(row, item, series, app.now())
    db.commit()


def _own(db: Db, access: Admin, past_id: UUID) -> PastRace:
    """Return a past race of the team."""
    row = db.get(PastRace, past_id)
    if row is None or row.team_id != access.team.id:
        raise not_found()
    return row


@router.put("/{past_id}")
def change(past_id: UUID, body: PastRaceBody, access: Admin, app: App, db: Db) -> PastRaceView:
    """Correct a line of the table."""
    row = _own(db, access, past_id)
    twin = select(PastRace.id).where(
        PastRace.team_id == access.team.id,
        PastRace.year == body.year,
        PastRace.name == body.name,
        PastRace.id != row.id,
    )
    if db.scalar(twin) is not None:
        raise ApiError(409, "already_there", "Esta prova já está na tabela nesse ano.")
    if row.name != body.name:
        row.settled = False
    series = known_series(db, access.team)
    row.year, row.name = body.year, body.name
    fill_line(row, body, series, app.now())
    db.commit()
    return line_view(row, series)


@router.put("/{past_id}/series", status_code=204)
def choose_series(past_id: UUID, body: Choice, access: Admin, db: Db) -> None:
    """Answer which series a line means."""
    row = _own(db, access, past_id)
    if body.series_key is not None:
        keys = {item.series_key for item in known_series(db, access.team)}
        if body.series_key not in keys:
            raise ApiError(422, "unknown_series", "Não conhecemos essa prova.")
    row.series_key, row.settled = body.series_key, True
    db.commit()


@router.delete("/{past_id}", status_code=204)
def delete_row(past_id: UUID, access: Admin, db: Db) -> None:
    """Delete a line."""
    db.delete(_own(db, access, past_id))
    db.commit()
