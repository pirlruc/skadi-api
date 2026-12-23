"""Routes that change a password."""

from fastapi import APIRouter, Request

from skadi.auth import accounts
from skadi.auth.caller import Caller
from skadi.auth.schemas import AddressOnly, NewPassword, PasswordChange
from skadi.auth.throttle import (
    LOGIN_PAIR,
    spend,
    spend_mail,
)
from skadi.deps import App, Db
from skadi.errors import NOTHING

router = APIRouter(prefix="/api/v1/auth", tags=["auth"])


@router.post("/password/forgot", status_code=202, responses=NOTHING)
def forgot(body: AddressOnly, request: Request, app: App, db: Db) -> None:
    """Send a link for a new password. The reply does not tell whether the account exists."""
    spend_mail(request, app, db, body.email)
    user = accounts.find_user(db, body.email)
    if user is not None and user.disabled_at is None:
        accounts.send_link(app, db, user, "reset")
        db.commit()


@router.post("/password/reset", status_code=204)
def reset(body: NewPassword, app: App, db: Db) -> None:
    """Set a new password with the token of a mail."""
    accounts.reset_password(app, db, body.token, body.password)
    db.commit()


@router.post("/password/change", status_code=204)
def change_password(body: PasswordChange, caller: Caller, app: App, db: Db) -> None:
    """Set a new password and end the other sessions."""
    spend(app, db, LOGIN_PAIR, str(caller.user.id))
    accounts.change_password(db, caller.user, caller.session, body.current, body.password)
    db.commit()
