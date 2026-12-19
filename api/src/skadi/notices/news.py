"""Tell athletes about changes in races, and about dates that are near."""

from datetime import timedelta
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from skadi.catalog.models import Race
from skadi.deps import Context
from skadi.notices.notify import notify
from skadi.notices.texts import TEXTS
from skadi.season.models import Enrollment, TeamRace
from skadi.season.pricing import quote
from skadi.teams.queries import members_with

_SOON = timedelta(hours=48)


def going(db: Session, entry: TeamRace) -> dict[UUID, Enrollment]:
    """Return who is going to a race."""
    rows = db.scalars(
        select(Enrollment).where(
            Enrollment.team_race_id == entry.id, Enrollment.status != "cancelled"
        )
    )
    return {row.user_id: row for row in rows}


def tell_change(app: Context, db: Session, race_id: UUID, kind: str, change_id: UUID) -> None:
    """Tell everybody who goes about one entry of the change feed."""
    if kind not in TEXTS:
        return
    chosen = select(TeamRace).where(TeamRace.race_id == race_id, TeamRace.stage == "selected")
    for entry in db.scalars(chosen):
        people = going(db, entry)
        notify(db, app.now(), people, kind, entry.team_id, race_id, str(change_id))


def remind(app: Context, db: Session, _payload: dict[str, str]) -> None:
    """Remind people of team deadlines and of prices that rise."""
    rows = db.execute(
        select(TeamRace, Race)
        .join(Race, Race.id == TeamRace.race_id)
        .where(TeamRace.stage == "selected", Race.start_date >= app.now().date())
    )
    for entry, race in rows:
        _remind_deadline(app, db, entry)
        _remind_price(app, db, entry, race)


def _remind_deadline(app: Context, db: Session, entry: TeamRace) -> None:
    """Tell the members who have not signed up."""
    now, end = app.now(), entry.deadline
    if end is None or not now < end <= now + _SOON:
        return
    members = {row.user_id for row in members_with(db, entry.team_id)}
    missing = members - going(db, entry).keys()
    notify(db, now, missing, "deadline", entry.team_id, entry.race_id, end.isoformat())


def _remind_price(app: Context, db: Session, entry: TeamRace, race: Race) -> None:
    """Tell the admins while somebody still waits for the enrollment."""
    now, facts = app.now(), race.facts
    waiting = [row for row in going(db, entry).values() if row.status in ("interested", "approved")]
    for row in waiting:
        price = quote(facts, row.distance_id, now, row.federated)
        if price is not None and price.ends_at <= now + _SOON and price.rises():
            admins = [item.user_id for item in members_with(db, entry.team_id, "admin")]
            about = price.ends_at.isoformat()
            notify(db, now, admins, "price_rise", entry.team_id, race.id, about)
