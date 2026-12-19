"""Routes of the team key."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter
from pydantic import BaseModel, Field
from sqlalchemy import select

from skadi.auth.models import User
from skadi.deps import App, Db
from skadi.errors import ApiError
from skadi.fields import Body
from skadi.teams.access import Access, Admin, Member
from skadi.teams.models import Membership
from skadi.teams.queries import lock_team
from skadi.vault.documents import PublicKey, Sealed
from skadi.vault.models import TeamKey, TeamKeyWrap, UserVault
from skadi.vault.sharing import ask_again
from skadi.vault.team_keys import newest_key, retire

router = APIRouter(prefix="/api/v1/teams/{team_id}/key", tags=["vault"])


class WrapBody(Body):
    """The private key, sealed to one admin."""

    user_id: UUID
    sealed: Sealed


class KeyBody(Body):
    """A new version of the key, with a copy for each admin who has a vault."""

    version: Annotated[int, Field(ge=1)]
    public_key: PublicKey
    wraps: Annotated[list[WrapBody], Field(min_length=1, max_length=50)]


class AdminKey(BaseModel):
    """An admin, and whether they can open envelopes."""

    user_id: UUID
    alias: str
    public_key: str | None
    has_key: bool


class KeyView(BaseModel):
    """The key of a team as one member sees it."""

    # Zero before the first key.
    version: int
    public_key: str | None
    # False after an admin left, until another admin creates a new version.
    usable: bool
    own_wrap: Sealed | None
    # Only for admins.
    admins: list[AdminKey]


def _admins(db: Db, team_id: UUID, version: int) -> list[AdminKey]:
    """List the admins with their public keys."""
    rows = db.execute(
        select(User, UserVault, TeamKeyWrap)
        .join(Membership, Membership.user_id == User.id)
        .outerjoin(UserVault, UserVault.user_id == User.id)
        .outerjoin(
            TeamKeyWrap,
            (TeamKeyWrap.user_id == User.id)
            & (TeamKeyWrap.team_id == team_id)
            & (TeamKeyWrap.version == version),
        )
        .where(Membership.team_id == team_id, Membership.role == "admin")
        .order_by(User.alias, User.id)
    )
    return [
        AdminKey(
            user_id=user.id,
            alias=user.alias,
            public_key=vault.public_key if vault else None,
            has_key=wrap is not None,
        )
        for user, vault, wrap in rows
    ]


def _show(db: Db, access: Access) -> KeyView:
    """Describe the newest key."""
    key = newest_key(db, access.team.id)
    version = key.version if key else 0
    wrap = db.get(TeamKeyWrap, (access.team.id, version, access.user.id))
    return KeyView(
        version=version,
        public_key=key.public_key if key else None,
        usable=key is not None and key.retired_at is None,
        own_wrap=Sealed.model_validate_json(wrap.sealed) if wrap else None,
        admins=_admins(db, access.team.id, version) if access.role == "admin" else [],
    )


@router.get("")
def get_key(access: Member, db: Db) -> KeyView:
    """Return the key that envelopes must use."""
    return _show(db, access)


def _add_wraps(db: Db, access: Access, version: int, wraps: list[WrapBody]) -> None:
    """Store the copies. Only admins can get one."""
    known = {row.user_id for row in _admins(db, access.team.id, version) if row.public_key}
    if not {item.user_id for item in wraps} <= known:
        raise ApiError(422, "not_an_admin", "A chave só pode ir para administradores com cofre.")
    for item in wraps:
        sealed = item.sealed.model_dump_json()
        db.merge(
            TeamKeyWrap(
                team_id=access.team.id, version=version, user_id=item.user_id, sealed=sealed
            )
        )


@router.post("", status_code=201)
def create_key(body: KeyBody, access: Admin, app: App, db: Db) -> KeyView:
    """Start a new version. Envelopes for the old one are deleted."""
    lock_team(db, access.team.id)
    newest = newest_key(db, access.team.id)
    if body.version != (newest.version if newest else 0) + 1:
        raise ApiError(409, "key_changed", "Outro administrador já criou uma chave.")
    if access.user.id not in {item.user_id for item in body.wraps}:
        raise ApiError(422, "own_copy_missing", "Falta a tua cópia da chave.")
    retire(app, db, access.team.id)
    db.add(
        TeamKey(
            team_id=access.team.id,
            version=body.version,
            public_key=body.public_key,
            created_at=app.now(),
        )
    )
    db.flush()
    _add_wraps(db, access, body.version, body.wraps)
    ask_again(app, db, access.team.id, body.version)
    db.commit()
    return _show(db, access)


@router.post("/{version}/wraps", status_code=204)
def give_key(version: int, body: WrapBody, access: Admin, db: Db) -> None:
    """Let another admin open envelopes. Only somebody who has the key can seal it."""
    lock_team(db, access.team.id)
    newest = newest_key(db, access.team.id)
    if newest is None or newest.version != version or newest.retired_at is not None:
        raise ApiError(409, "key_changed", "Esta chave já não está em uso.")
    if db.get(TeamKeyWrap, (access.team.id, version, access.user.id)) is None:
        raise ApiError(403, "no_key", "Só quem tem a chave a pode partilhar.")
    _add_wraps(db, access, version, [body])
    db.commit()
