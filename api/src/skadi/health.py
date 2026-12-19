"""Liveness and readiness."""

from fastapi import APIRouter
from pydantic import BaseModel
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from skadi import __version__
from skadi.deps import Db
from skadi.errors import ApiError

router = APIRouter(prefix="/api/v1", tags=["health"])


class Health(BaseModel):
    """State of the service."""

    status: str
    version: str


@router.get("/health")
def health() -> Health:
    """Report that the process answers."""
    return Health(status="ok", version=__version__)


@router.get("/ready")
def ready(db: Db) -> Health:
    """Report that the database answers and its schema exists."""
    try:
        db.execute(text("select version_num from alembic_version"))
    except SQLAlchemyError as error:
        raise ApiError(503, "database_unavailable", "A base de dados não responde.") from error
    return Health(status="ready", version=__version__)
