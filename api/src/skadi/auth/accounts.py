"""Create accounts, check passwords, and follow mail links."""

from datetime import timedelta
from uuid import UUID

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from skadi.auth.models import AuthSession, MailToken, User
from skadi.auth.passwords import hash_password, password_matches
from skadi.auth.sessions import close_all
from skadi.deps import Context
from skadi.errors import ApiError
from skadi.mailing import queue_mail, queue_token_mail
from skadi.tokens import read_link_token

_LIFETIME = {"verify": timedelta(hours=48), "reset": timedelta(hours=1)}


def find_user(db: Session, email: str) -> User | None:
    """Return the account of an address."""
    return db.scalar(select(User).where(User.email == email))


def create_user(app: Context, db: Session, email: str, alias: str, password: str) -> User:
    """Store a new account that has not proved its address."""
    user = User(email=email, alias=alias, password_hash=hash_password(password))
    user.created_at = app.now()
    db.add(user)
    db.flush()
    return user


def send_link(app: Context, db: Session, user: User, purpose: str) -> None:
    """Queue a mail with a new link. Older links of the same kind stop working."""
    now = app.now()
    db.execute(delete(MailToken).where(MailToken.user_id == user.id, MailToken.purpose == purpose))
    token = MailToken(user_id=user.id, purpose=purpose, expires_at=now + _LIFETIME[purpose])
    db.add(token)
    db.flush()
    queue_token_mail(db, now, token)


def register(app: Context, db: Session, email: str, alias: str, password: str) -> None:
    """Create an account, or tell its owner by mail that it already exists."""
    user = find_user(db, email)
    if user is None:
        send_link(app, db, create_user(app, db, email, alias, password), "verify")
        return
    # Takes the time of a new account, so the reply does not tell the two cases apart.
    hash_password(password)
    if user.email_verified_at is None:
        send_link(app, db, user, "verify")
    else:
        queue_mail(db, app.now(), "exists", user.id)


def sign_in(app: Context, db: Session, email: str, password: str) -> User:
    """Return the account when the password is right."""
    user = find_user(db, email)
    if not password_matches(user.password_hash if user else None, password) or user is None:
        raise ApiError(401, "invalid_credentials", "O e-mail ou a palavra-passe não estão certos.")
    if user.disabled_at is not None:
        raise ApiError(403, "disabled", "Esta conta está desativada.")
    if user.email_verified_at is None:
        send_link(app, db, user, "verify")
        db.commit()
        raise ApiError(
            403, "email_not_verified", "Confirma o teu e-mail. Enviámos uma nova ligação."
        )
    return user


def use_link(app: Context, db: Session, purpose: str, token: str) -> User:
    """Return the owner of a mail link and make the link useless."""
    row_id = read_link_token(app.settings, purpose, token)
    owner = row_id and db.scalar(
        delete(MailToken)
        .where(MailToken.id == row_id, MailToken.purpose == purpose)
        .where(MailToken.expires_at > app.now())
        .returning(MailToken.user_id)
    )
    user = db.get(User, owner) if isinstance(owner, UUID) else None
    if user is None:
        raise ApiError(400, "invalid_link", "Esta ligação já não é válida. Pede uma nova.")
    return user


def verify(app: Context, db: Session, token: str) -> None:
    """Mark the address of an account as proved."""
    user = use_link(app, db, "verify", token)
    user.email_verified_at = app.now()


def reset_password(app: Context, db: Session, token: str, password: str) -> None:
    """Set a password from a mail link and end every session. The vault is not involved."""
    user = use_link(app, db, "reset", token)
    user.password_hash = hash_password(password)
    user.email_verified_at = user.email_verified_at or app.now()
    close_all(db, user)


def change_password(
    db: Session, user: User, session: AuthSession, current: str, password: str
) -> None:
    """Set a new password and end the other sessions."""
    check_password(user, current)
    user.password_hash = hash_password(password)
    close_all(db, user, keep=session)


def check_password(user: User, password: str) -> None:
    """Ask for the password again before a sensitive change."""
    if not password_matches(user.password_hash, password):
        raise ApiError(403, "wrong_password", "A palavra-passe atual não está certa.")
