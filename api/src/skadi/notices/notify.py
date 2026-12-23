"""Tell people something once."""

from collections.abc import Iterable
from datetime import datetime
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from skadi.deps import Context
from skadi.jobs.queue import enqueue
from skadi.logging import log
from skadi.notices.models import Notice, NoticeSettings, PushAddress
from skadi.notices.push import GONE, authorization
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
        if added is None:
            continue
        chosen = db.get(NoticeSettings, user_id)
        if kind in MAILED and (chosen is None or chosen.mail):
            enqueue(db, now, "mail", {"about": "notice", "id": str(added)})
        browser = select(PushAddress.id).where(PushAddress.user_id == user_id).limit(1)
        if db.scalars(browser).one_or_none() is not None:
            enqueue(db, now, "push", {"user": str(user_id)}, f"push:{user_id}:{now.isoformat()}")


def deliver_push(app: Context, db: Session, payload: dict[str, str]) -> None:
    """Wake the browsers of a person."""
    user_id = UUID(payload["user"])
    for row in db.scalars(select(PushAddress).where(PushAddress.user_id == user_id)).all():
        try:
            status = app.push(row.address, authorization(app.settings, row.address, app.now()))
        except Exception as error:  # pylint: disable=broad-exception-caught
            # One browser that fails must not repeat the push to the others.
            log("push failed", code=type(error).__name__)
            continue
        if status in GONE:
            db.delete(row)
