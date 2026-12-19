"""Routes of shared cars and lodging."""

from datetime import datetime
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter
from pydantic import BaseModel, Field
from sqlalchemy import select

from skadi.auth.models import User
from skadi.deps import Db
from skadi.errors import ApiError, not_found
from skadi.fields import Body, Line
from skadi.season.models import TeamRace
from skadi.season.queries import get_entry
from skadi.social.models import Trip, TripPlace
from skadi.teams.access import Access, Member

router = APIRouter(prefix="/api/v1/teams/{team_id}", tags=["social"])


class TripBody(Body):
    """An offer to teammates."""

    kind: Literal["car", "lodging"]
    # Where the car leaves, or where the beds are.
    place: Line
    starts_at: datetime | None = None
    places: Annotated[int, Field(ge=1, le=50)]
    notes: Annotated[str, Field(max_length=500)] = ""


class Person(BaseModel):
    """A member by alias."""

    user_id: UUID
    alias: str


class TripView(BaseModel):
    """An offer, and who takes part."""

    id: UUID
    kind: str
    place: str
    starts_at: datetime | None
    places: int
    notes: str
    host: Person
    guests: list[Person]


@router.get("/season/{race_id}/trips")
def trips(race_id: UUID, access: Member, db: Db) -> list[TripView]:
    """List the offers for a race."""
    entry, _ = get_entry(db, access.team.id, race_id)
    offers = db.scalars(
        select(Trip)
        .where(Trip.team_race_id == entry.id)
        .order_by(Trip.kind, Trip.starts_at, Trip.id)
    ).all()
    taken = db.execute(
        select(TripPlace.trip_id, User)
        .join(User, User.id == TripPlace.user_id)
        .where(TripPlace.trip_id.in_([offer.id for offer in offers]))
        .order_by(User.alias)
    ).all()
    return [
        TripView(
            id=offer.id,
            kind=offer.kind,
            place=offer.place,
            starts_at=offer.starts_at,
            places=offer.places,
            notes=offer.notes,
            host=_person(db.get_one(User, offer.user_id)),
            guests=[_person(user) for trip_id, user in taken if trip_id == offer.id],
        )
        for offer in offers
    ]


def _person(user: User) -> Person:
    """Show a member by alias."""
    return Person(user_id=user.id, alias=user.alias)


@router.post("/season/{race_id}/trips", status_code=204)
def offer_trip(race_id: UUID, body: TripBody, access: Member, db: Db) -> None:
    """Offer places."""
    entry, _ = get_entry(db, access.team.id, race_id)
    db.add(
        Trip(
            team_race_id=entry.id,
            user_id=access.user.id,
            kind=body.kind,
            place=body.place,
            starts_at=body.starts_at,
            places=body.places,
            notes=body.notes,
        )
    )
    db.commit()


def _trip(db: Db, access: Access, trip_id: UUID) -> Trip:
    """Lock and return an offer of the team."""
    row = db.get(Trip, trip_id, with_for_update=True)
    entry = db.get(TeamRace, row.team_race_id) if row else None
    if row is None or entry is None or entry.team_id != access.team.id:
        raise not_found()
    return row


@router.delete("/trips/{trip_id}", status_code=204)
def withdraw_trip(trip_id: UUID, access: Member, db: Db) -> None:
    """Withdraw an offer. Admins can withdraw any of them."""
    row = _trip(db, access, trip_id)
    if row.user_id != access.user.id and access.role != "admin":
        raise ApiError(403, "not_yours", "Só quem oferece a pode retirar.")
    db.delete(row)
    db.commit()


@router.put("/trips/{trip_id}/place", status_code=204)
def take_place(trip_id: UUID, access: Member, db: Db) -> None:
    """Take one place."""
    row = _trip(db, access, trip_id)
    if row.user_id == access.user.id:
        raise ApiError(409, "own_trip", "Já tens lugar na tua própria oferta.")
    taken = set(db.scalars(select(TripPlace.user_id).where(TripPlace.trip_id == row.id)))
    if access.user.id not in taken:
        if len(taken) >= row.places:
            raise ApiError(409, "trip_full", "Já não há lugares.")
        db.add(TripPlace(trip_id=row.id, user_id=access.user.id))
    db.commit()


@router.delete("/trips/{trip_id}/place", status_code=204)
def leave_place(trip_id: UUID, access: Member, db: Db) -> None:
    """Give the place back."""
    _trip(db, access, trip_id)
    own = db.get(TripPlace, (trip_id, access.user.id))
    if own is None:
        raise not_found()
    db.delete(own)
    db.commit()
