"""Routes of the audit log."""

from typing import Annotated

from fastapi import APIRouter, Query
from pydantic import BaseModel
from sqlalchemy import select

from skadi.auth.caller import Caller
from skadi.deps import App, Db
from skadi.signing import b64, derive, point
from skadi.vault.audit import SIGNING_LABEL
from skadi.vault.models import AuditEntry

router = APIRouter(prefix="/api/v1/me/audit", tags=["vault"])


class AuditLine(BaseModel):
    """One entry as it was signed. Do not parse and write it again before checking."""

    entry: str
    hash: str
    signature: str


class AuditPage(BaseModel):
    """Entries after the last one that the device has."""

    public_key: str
    items: list[AuditLine]
    more: bool


_PAGE = 200


@router.get("")
def audit_log(
    caller: Caller, app: App, db: Db, after: Annotated[int, Query(ge=0)] = 0
) -> AuditPage:
    """Return the next entries of the own log."""
    rows = db.scalars(
        select(AuditEntry)
        .where(AuditEntry.athlete_id == caller.user.id, AuditEntry.sequence > after)
        .order_by(AuditEntry.sequence)
        .limit(_PAGE + 1)
    ).all()
    return AuditPage(
        public_key=b64(point(derive(app.settings, SIGNING_LABEL))),
        items=[
            AuditLine(entry=row.entry, hash=row.hash, signature=row.signature)
            for row in rows[:_PAGE]
        ],
        more=len(rows) > _PAGE,
    )
