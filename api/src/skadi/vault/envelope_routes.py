"""Routes for athletes: answer questions, share, and revoke."""

from datetime import datetime, timedelta
from uuid import UUID

from fastapi import APIRouter
from pydantic import BaseModel
from sqlalchemy import select

from skadi.auth.caller import Caller
from skadi.deps import App, Db
from skadi.errors import ApiError, not_found
from skadi.season.models import Enrollment, TeamRace
from skadi.teams.models import Membership
from skadi.teams.queries import lock_team
from skadi.vault.audit import lock_athlete, record
from skadi.vault.documents import EnvelopeBody
from skadi.vault.drops import close, drop, event_of, lock_envelopes
from skadi.vault.models import Envelope
from skadi.vault.sharing import ANSWER_TIME
from skadi.vault.team_keys import newest_key

router = APIRouter(prefix="/api/v1/me", tags=["vault"])

_LONGEST = timedelta(days=30)


class SharedView(BaseModel):
    """An envelope of the signed-in athlete."""

    id: UUID
    team_id: UUID
    race_id: UUID
    distance_id: UUID
    fields: list[str]
    created_at: datetime
    expires_at: datetime
    opened_at: datetime | None


def _latest_expiry(entry: TeamRace, now: datetime) -> datetime:
    """Return how long an envelope may live: the deadline plus 72 hours, at most 30 days."""
    short = now + ANSWER_TIME
    planned = entry.deadline + ANSWER_TIME if entry.deadline else short
    return min(max(short, planned), now + _LONGEST)


def _target(db: Db, caller: Caller, body: EnvelopeBody) -> tuple[Enrollment, TeamRace]:
    """Find the enrollment that an envelope is for."""
    found = db.execute(
        select(Enrollment, TeamRace)
        .join(TeamRace, TeamRace.id == Enrollment.team_race_id)
        .join(
            Membership,
            (Membership.team_id == TeamRace.team_id) & (Membership.user_id == Enrollment.user_id),
        )
        .where(TeamRace.team_id == body.team_id, TeamRace.race_id == body.race_id)
        .where(Enrollment.user_id == caller.user.id)
    ).one_or_none()
    if found is None or body.athlete_id != caller.user.id:
        raise not_found()
    return found[0], found[1]


def _check(app: App, db: Db, body: EnvelopeBody, row: Enrollment, entry: TeamRace) -> None:
    """Refuse an envelope that the team could not open or does not need."""
    if row.status not in ("interested", "approved"):
        raise ApiError(409, "not_needed", "Esta inscrição já não precisa dos teus dados.")
    # Without a distance, the race stands in its place.
    if body.distance_id != (row.distance_id or entry.race_id):
        raise ApiError(409, "other_distance", "Mudaste de distância. Volta a partilhar.")
    key = newest_key(db, body.team_id)
    if key is None or key.retired_at is not None or key.version != body.team_key_version:
        raise ApiError(409, "key_changed", "A chave da equipa mudou. Volta a partilhar.")
    if not app.now() < body.expires_at <= _latest_expiry(entry, app.now()):
        raise ApiError(422, "invalid_expiry", "A validade desta partilha não é permitida.")


@router.post("/envelopes", status_code=201)
def share(body: EnvelopeBody, caller: Caller, app: App, db: Db) -> SharedView:
    """Store an envelope. It replaces the one for the same race and answers a question."""
    lock_team(db, body.team_id)
    row, entry = _target(db, caller, body)
    _check(app, db, body, row, entry)
    if db.get(Envelope, body.id) is not None:
        raise ApiError(409, "already_shared", "Esta partilha já existe.")
    close(app, db, row.id, "revoked", caller.user.id)
    envelope = Envelope(
        id=body.id,
        enrollment_id=row.id,
        team_id=body.team_id,
        user_id=caller.user.id,
        race_id=body.race_id,
        distance_id=body.distance_id,
        key_version=body.team_key_version,
        fields=sorted(body.fields),
        expires_at=body.expires_at,
        sealed=body.sealed.model_dump_json(),
        created_at=app.now(),
    )
    db.add(envelope)
    record(app, db, event_of(envelope, "shared", caller.user.id))
    db.commit()
    return _shared(envelope)


def _shared(row: Envelope) -> SharedView:
    """Describe an envelope to its athlete."""
    return SharedView(
        id=row.id,
        team_id=row.team_id,
        race_id=row.race_id,
        distance_id=row.distance_id,
        fields=row.fields,
        created_at=row.created_at,
        expires_at=row.expires_at,
        opened_at=row.opened_at,
    )


@router.get("/envelopes")
def shared(caller: Caller, db: Db) -> list[SharedView]:
    """List what is shared now."""
    rows = db.scalars(
        select(Envelope).where(Envelope.user_id == caller.user.id).order_by(Envelope.expires_at)
    )
    return [_shared(row) for row in rows]


@router.delete("/envelopes/{envelope_id}", status_code=204)
def revoke(envelope_id: UUID, caller: Caller, app: App, db: Db) -> None:
    """Delete an envelope now."""
    row = db.get(Envelope, envelope_id)
    if row is None or row.user_id != caller.user.id:
        raise not_found()
    lock_athlete(db, row.user_id)
    (row,) = lock_envelopes(db, [envelope_id]) or (None,)
    if row is None:
        raise not_found()
    drop(app, db, [row], "revoked", caller.user.id)
    db.commit()
