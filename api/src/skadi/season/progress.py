"""The order in which an enrollment moves."""

from sqlalchemy.orm import Session

from skadi.catalog.models import Race
from skadi.deps import Context
from skadi.errors import ApiError
from skadi.notices.notify import notify
from skadi.season.ledger import take_quote
from skadi.season.models import Enrollment
from skadi.teams.access import Access
from skadi.vault.drops import close

_NEXT = {
    "interested": {"approved", "cancelled"},
    "approved": {"interested", "enrolled", "cancelled"},
    "enrolled": {"approved", "confirmed", "cancelled"},
    "confirmed": {"enrolled", "cancelled"},
    "cancelled": {"interested"},
}


def move(
    app: Context, db: Session, access: Access, race: Race, row: Enrollment, status: str
) -> None:
    """Take an enrollment one step further and tell the athlete."""
    if status == row.status:
        return
    if status not in _NEXT[row.status]:
        raise ApiError(409, "wrong_order", "Esta inscrição não pode passar para esse estado.")
    now, team_id, actor_id = app.now(), access.team.id, access.user.id
    if status in ("approved", "enrolled") and row.actual_price_cents is None:
        take_quote(row, race.facts, now)
    row.status, row.updated_at = status, now
    if status in ("enrolled", "cancelled"):
        close(app, db, row.id, "enrolled" if status == "enrolled" else "revoked", actor_id)
    if status != "interested":
        notify(db, now, [row.user_id], status, team_id, race.id, now.isoformat())
