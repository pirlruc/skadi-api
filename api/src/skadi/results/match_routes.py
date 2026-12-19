"""Routes to answer a match or to delete a result."""

from uuid import UUID

from fastapi import APIRouter

from skadi.deps import Db
from skadi.errors import not_found
from skadi.results.models import Result
from skadi.teams.access import Access, Member

router = APIRouter(prefix="/api/v1/teams/{team_id}/results", tags=["results"])


def _reach(db: Db, access: Access, result_id: UUID) -> Result:
    """Return a result that the caller may change: their own, or any for an admin."""
    row = db.get(Result, result_id)
    allowed = access.role == "admin" or (row is not None and row.user_id == access.user.id)
    if row is None or row.team_id != access.team.id or not allowed:
        raise not_found()
    return row


@router.post("/{result_id}/confirm", status_code=204)
def confirm(result_id: UUID, access: Member, db: Db) -> None:
    """Say that a match is right."""
    _reach(db, access, result_id).confirmed = True
    db.commit()


@router.delete("/{result_id}", status_code=204)
def delete_result(result_id: UUID, access: Member, db: Db) -> None:
    """Delete a result, or say that a match is wrong."""
    db.delete(_reach(db, access, result_id))
    db.commit()
