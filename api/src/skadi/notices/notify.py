"""Tell people something once."""

from collections.abc import Iterable
from datetime import datetime
from uuid import UUID

from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from skadi.jobs.queue import enqueue
from skadi.notices.models import Notice
from skadi.notices.texts import MAILED


def notify(
    db: Session,
    now: datetime,
    users: Iterable[UUID],
    kind: str,
    team_id: UUID,
    race_id: UUID,
    about: str = "",
) -> None:
    """Add a notice for each person in the transaction of the caller.

    `about` separates two events of the same kind, such as two requests.
    """
    for user_id in users:
        row = insert(Notice).values(
            user_id=user_id,
            team_id=team_id,
            race_id=race_id,
            kind=kind,
            dedupe_key=f"{kind}:{user_id}:{team_id}:{race_id}:{about}",
            created_at=now,
        )
        added = db.scalar(row.on_conflict_do_nothing().returning(Notice.id))
        if added is not None and kind in MAILED:
            enqueue(db, now, "mail", {"about": "notice", "id": str(added)})
