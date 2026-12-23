"""The calendar of one person, for calendar apps that cannot sign in."""

from typing import Any
from uuid import UUID

from fastapi import APIRouter, Response
from sqlalchemy import select

from skadi.catalog.models import Race
from skadi.deps import App, Db
from skadi.errors import not_found
from skadi.notices.ics import Appointment, calendar
from skadi.notices.models import CalendarFeed
from skadi.season.models import Enrollment, TeamRace
from skadi.teams.models import Membership
from skadi.tokens import read_link_token

router = APIRouter(prefix="/api/v1/calendar", tags=["notices"])


def _races(app: App, db: Db, user_id: UUID) -> list[Appointment]:
    """List the races that a person goes to, and the open deadlines of the teams."""
    rows = db.execute(
        select(TeamRace, Race, Enrollment)
        .join(Race, Race.id == TeamRace.race_id)
        .join(Membership, Membership.team_id == TeamRace.team_id)
        .outerjoin(
            Enrollment,
            (Enrollment.team_race_id == TeamRace.id) & (Enrollment.user_id == user_id),
        )
        .where(Membership.user_id == user_id, TeamRace.stage == "selected")
        .order_by(Race.start_date)
    )
    found = []
    for entry, race, own in rows:
        facts = race.facts
        link = f"{app.settings.public_url}/equipas/{entry.team_id}/provas/{race.id}"
        goes = own is not None and own.status != "cancelled"
        title = facts.name if goes else f"Prazo: {facts.name}"
        start = race.start_date if goes else entry.deadline
        if start is not None:
            uid = f"{entry.id}-{'race' if goes else 'deadline'}"
            place = facts.municipality
            found.append(Appointment(uid, title, place, link, start, race.updated_at))
    return found


_ICS: dict[int | str, dict[str, Any]] = {
    200: {"content": {"text/calendar": {"schema": {"type": "string"}}}}
}


@router.get("/{token}.ics", response_class=Response, responses=_ICS)
def feed(token: str, app: App, db: Db) -> Response:
    """Return the calendar. The address is the only key, so it holds no personal data."""
    feed_id = read_link_token(app.settings, "calendar", token)
    row = db.get(CalendarFeed, feed_id) if feed_id else None
    if row is None:
        raise not_found()
    body = calendar("Provas da equipa", _races(app, db, row.user_id))
    return Response(body, media_type="text/calendar; charset=utf-8")
