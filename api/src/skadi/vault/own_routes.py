"""Routes of the own vault: public key, completeness, and the encrypted backup."""

from datetime import datetime
from typing import Annotated

from fastapi import APIRouter
from pydantic import BaseModel, Field
from sqlalchemy import delete

from skadi.auth.caller import Caller
from skadi.deps import App, Db
from skadi.errors import ApiError
from skadi.fields import Body
from skadi.vault.documents import Digest, FieldName, PublicKey, VaultBackup
from skadi.vault.models import TeamKeyWrap, UserVault

router = APIRouter(prefix="/api/v1/me/vault", tags=["vault"])


class VaultBody(Body):
    """The state of the vault after a change on a device."""

    # Revision that the device changed. Zero creates the vault.
    based_on: Annotated[int, Field(ge=0)]
    revision: Annotated[int, Field(ge=1)]
    public_key: PublicKey
    checksum: Digest
    filled_fields: Annotated[list[FieldName], Field(max_length=13)]
    backup: VaultBackup | None = None


class VaultView(BaseModel):
    """What the server holds of the vault."""

    revision: int
    public_key: str
    checksum: str
    filled_fields: list[str]
    backup: VaultBackup | None
    updated_at: datetime


def _view(row: UserVault) -> VaultView:
    """Show the vault to its owner."""
    return VaultView(
        revision=row.revision,
        public_key=row.public_key,
        checksum=row.checksum,
        filled_fields=row.filled_fields,
        backup=VaultBackup.model_validate_json(row.backup) if row.backup else None,
        updated_at=row.updated_at,
    )


@router.get("")
def get_vault(caller: Caller, db: Db) -> VaultView | None:
    """Return the vault, or nothing when there is none yet."""
    row = db.get(UserVault, caller.user.id)
    return _view(row) if row else None


def _check_backup(body: VaultBody, caller: Caller) -> None:
    """Refuse a backup of another account or another revision."""
    own = body.backup is None or (
        body.backup.user_id == caller.user.id and body.backup.revision == body.revision
    )
    if body.revision <= body.based_on or not own:
        raise ApiError(422, "invalid_vault", "Esta cópia do cofre não é válida.")


@router.put("")
def put_vault(body: VaultBody, caller: Caller, app: App, db: Db) -> VaultView:
    """Store the state of the vault. A device with an old copy has to read first."""
    _check_backup(body, caller)
    row = db.get(UserVault, caller.user.id, with_for_update=True)
    if body.based_on != (row.revision if row else 0):
        raise ApiError(409, "vault_changed", "O cofre mudou noutro dispositivo.")
    if row is None:
        row = UserVault(user_id=caller.user.id, public_key=body.public_key)
        db.add(row)
    if row.public_key != body.public_key:
        # Nobody can open what was sealed to the old key.
        db.execute(delete(TeamKeyWrap).where(TeamKeyWrap.user_id == caller.user.id))
    row.revision, row.public_key, row.checksum = body.revision, body.public_key, body.checksum
    row.filled_fields = sorted(body.filled_fields)
    row.backup = body.backup.model_dump_json(exclude_none=True) if body.backup else None
    row.updated_at = app.now()
    db.commit()
    return _view(row)


@router.delete("", status_code=204)
def delete_vault(caller: Caller, db: Db) -> None:
    """Forget the vault and its backup. The copy on the device stays."""
    db.execute(delete(TeamKeyWrap).where(TeamKeyWrap.user_id == caller.user.id))
    db.execute(delete(UserVault).where(UserVault.user_id == caller.user.id))
    db.commit()
