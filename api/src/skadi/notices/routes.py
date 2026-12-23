"""Routes of the notices of the signed-in person."""

from datetime import datetime
from uuid import UUID

from fastapi import APIRouter
from pydantic import AwareDatetime, BaseModel
from sqlalchemy import func, select, update

from skadi.auth.caller import Caller
from skadi.catalog.models import Race
from skadi.deps import App, Db
from skadi.fields import Body
from skadi.notices.models import Notice
from skadi.notices.texts import TEXTS

router = APIRouter(prefix="/api/v1/me/notices", tags=["notices"])

_SHOWN = 100


class NoticeView(BaseModel):
    """One notice in the language of the app."""

    id: UUID
    team_id: UUID
    race_id: UUID
    kind: str
    text: str
    created_at: datetime
    read: bool


class NoticePage(BaseModel):
    """The latest notices, and how many were not read."""

    unread: int
    items: list[NoticeView]


class ReadUntil(Body):
    """Everything up to this moment was read."""

    until: AwareDatetime


@router.get("")
def notices(caller: Caller, db: Db) -> NoticePage:
    """List the latest notices."""
    own = Notice.user_id == caller.user.id
    rows = db.execute(
        select(Notice, Race)
        .join(Race, Race.id == Notice.race_id)
        .where(own)
        .order_by(Notice.created_at.desc(), Notice.id)
        .limit(_SHOWN)
    )
    count: int | None = db.scalar(select(func.count()).where(own, Notice.read_at.is_(None)))
    return NoticePage(
        unread=count or 0,
        items=[
            NoticeView(
                id=row.id,
                team_id=row.team_id,
                race_id=row.race_id,
                kind=row.kind,
                text=TEXTS[row.kind].format(race=race.facts.name),
                created_at=row.created_at,
                read=row.read_at is not None,
            )
            for row, race in rows
        ],
    )


@router.post("/read", status_code=204)
def mark_read(body: ReadUntil, caller: Caller, app: App, db: Db) -> None:
    """Mark notices as read."""
    db.execute(
        update(Notice)
        .where(
            Notice.user_id == caller.user.id,
            Notice.read_at.is_(None),
            Notice.created_at <= body.until,
        )
        .values(read_at=app.now())
    )
    db.commit()
