"""Routes of the races in a season."""

from collections import Counter
from datetime import date
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Query

from skadi.catalog.models import Race
from skadi.catalog.queries import get_race
from skadi.catalog.views import card
from skadi.deps import App, Db
from skadi.errors import ApiError
from skadi.notices.notify import notify
from skadi.season.ledger import share_cost
from skadi.season.models import TeamRace
from skadi.season.queries import entries, find_entry, get_entry, people
from skadi.season.terms import TermsBody, apply_terms, check_terms
from skadi.season.views import (
    EnrollmentView,
    SeasonCard,
    SeasonRace,
    enrollment_view,
    runner,
    terms,
)
from skadi.teams.access import Access, Admin, Member
from skadi.teams.queries import members_with
from skadi.vault.drops import close
from skadi.vault.sharing import sharing_of

router = APIRouter(prefix="/api/v1/teams/{team_id}/season", tags=["season"])


@router.get("")
def season(
    access: Member, app: App, db: Db, year: Annotated[int, Query(ge=2000, le=2100)]
) -> list[SeasonCard]:
    """List the races of a year."""
    rows = entries(db, access.team.id, date(year, 1, 1), date(year, 12, 31))
    everybody = people(db, [entry.id for entry, _ in rows])
    going = Counter(row.team_race_id for row, _ in everybody if row.status != "cancelled")
    own = {row.team_race_id: row for row, user in everybody if user.id == access.user.id}
    sharing = sharing_of(db, [row.id for row in own.values()])

    def mine(entry: TeamRace, race: Race) -> EnrollmentView | None:
        """Show the enrollment of the caller in one race."""
        row = own.get(entry.id)
        if row is None:
            return None
        return enrollment_view(row, access.user, race.facts, app.now(), sharing)

    return [
        SeasonCard(
            race=card(race),
            terms=terms(entry),
            going=going[entry.id],
            mine=mine(entry, race),
        )
        for entry, race in rows
    ]


@router.get("/{race_id}")
def season_race(race_id: UUID, access: Member, app: App, db: Db) -> SeasonRace:
    """Return what the team decided about a race, and who goes."""
    entry, race = get_entry(db, access.team.id, race_id)
    return _show(app, db, access, entry, race)


def _show(app: App, db: Db, access: Access, entry: TeamRace, race: Race) -> SeasonRace:
    """Describe a race of the season to one member."""
    rows = people(db, [entry.id])
    mine = [(row, user) for row, user in rows if user.id == access.user.id]
    sharing = sharing_of(db, [row.id for row, _ in mine])
    return SeasonRace(
        race_id=race.id,
        terms=terms(entry),
        runners=[runner(row, user) for row, user in rows if row.status != "cancelled"],
        mine=enrollment_view(*mine[0], race.facts, app.now(), sharing) if mine else None,
    )


@router.put("/{race_id}")
def decide(race_id: UUID, body: TermsBody, access: Admin, app: App, db: Db) -> SeasonRace:
    """Add a race to the season, or change its terms."""
    team_id = access.team.id
    race = get_race(db, team_id, race_id)
    check_terms(body, race)
    entry = find_entry(db, team_id, race_id)
    if entry is None:
        entry = TeamRace(team_id=team_id, race_id=race_id, created_at=app.now())
        db.add(entry)
    apply_terms(body, entry)
    db.flush()
    for row, _ in people(db, [entry.id]):
        share_cost(row, entry)
    if body.stage == "dropped":
        for row, _ in sorted(people(db, [entry.id]), key=lambda pair: pair[1].id):
            close(app, db, row.id, "revoked", access.user.id)
    if body.stage == "selected":
        others = [row.user_id for row in members_with(db, team_id)]
        others.remove(access.user.id)
        notify(db, app.now(), others, "race_selected", team_id, race_id)
    db.commit()
    return _show(app, db, access, entry, race)


@router.delete("/{race_id}", status_code=204)
def forget(race_id: UUID, access: Admin, db: Db) -> None:
    """Take a race out of the season when nobody goes."""
    entry, _ = get_entry(db, access.team.id, race_id)
    if any(row.status != "cancelled" for row, _ in people(db, [entry.id])):
        raise ApiError(409, "has_runners", "Ainda há atletas inscritos nesta prova.")
    db.delete(entry)
    db.commit()
