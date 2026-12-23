"""Reads that the tests of merged races share."""

from uuid import UUID

from sqlalchemy import select

from kit import Town
from skadi.catalog.models import Race
from skadi.notices.models import Notice


def id_of(path: str) -> UUID:
    """Return the id of a race from the path of its season entry."""
    return UUID(path.rsplit("/", 1)[1])


def source_of(town: Town, race_id: UUID) -> UUID:
    """Return the id that the scraper uses for a race."""
    with town.app.sessions() as db:
        found = db.get_one(Race, race_id).source_id
    assert found is not None
    return found


def races(town: Town) -> list[Race]:
    """List the races that the service has."""
    with town.app.sessions() as db:
        return list(db.scalars(select(Race)))


def notices(town: Town, kind: str) -> list[Notice]:
    """List the notices of a kind."""
    with town.app.sessions() as db:
        return list(db.scalars(select(Notice).where(Notice.kind == kind)))
