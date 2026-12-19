"""Invite people and let them in."""

from datetime import timedelta
from uuid import UUID

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from skadi.auth.accounts import create_user, find_user
from skadi.auth.models import User
from skadi.deps import Context
from skadi.errors import ApiError
from skadi.mailing import queue_mail
from skadi.teams.models import Invitation, Membership
from skadi.teams.queries import Role
from skadi.tokens import read_link_token

_LIFETIME = timedelta(days=14)


def invite(app: Context, db: Session, team_id: UUID, email: str, role: Role) -> Invitation:
    """Send an invitation. A new one for the same address replaces the old one."""
    user = find_user(db, email)
    if user is not None and db.get(Membership, (team_id, user.id)) is not None:
        raise ApiError(409, "already_member", "Esta pessoa já está na equipa.")
    db.execute(delete(Invitation).where(Invitation.team_id == team_id, Invitation.email == email))
    row = Invitation(team_id=team_id, email=email, role=role, expires_at=app.now() + _LIFETIME)
    db.add(row)
    db.flush()
    queue_mail(db, app.now(), "invite", row.id)
    return row


def open_invitation(app: Context, db: Session, token: str) -> Invitation:
    """Return the invitation of a link."""
    row_id = read_link_token(app.settings, "invite", token)
    row = row_id and db.scalar(select(Invitation).where(Invitation.id == row_id).with_for_update())
    if not isinstance(row, Invitation) or row.expires_at <= app.now():
        raise ApiError(400, "invalid_link", "Este convite já não é válido. Pede um novo.")
    return row


def join(app: Context, db: Session, row: Invitation, user: User) -> None:
    """Turn an invitation into a membership."""
    if row.email.casefold() != user.email.casefold():
        raise ApiError(403, "other_address", "Este convite é para outro endereço de e-mail.")
    if db.get(Membership, (row.team_id, user.id)) is None:
        db.add(Membership(team_id=row.team_id, user_id=user.id, role=row.role, joined_at=app.now()))
    db.delete(row)


def join_as_new(app: Context, db: Session, row: Invitation, alias: str, password: str) -> User:
    """Create the account of an invited address. The link already proved the address."""
    if find_user(db, row.email) is not None:
        raise ApiError(409, "account_exists", "Já tens conta. Entra para aceitares o convite.")
    user = create_user(app, db, row.email, alias, password)
    user.email_verified_at = app.now()
    join(app, db, row, user)
    return user
