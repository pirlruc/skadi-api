"""Routes of accounts and sessions."""

from fastapi import APIRouter, Request, Response

from skadi.auth import accounts
from skadi.auth.caller import Caller, clear_cookie, set_cookie
from skadi.auth.refresh import rotate
from skadi.auth.schemas import (
    LinkToken,
    Login,
    Refresh,
    Registration,
    SignedIn,
    Tokens,
)
from skadi.auth.sessions import ACCESS, Opened, open_session
from skadi.auth.throttle import (
    LOGIN_IP,
    LOGIN_PAIR,
    LOGIN_PAIR_HOUR,
    caller_address,
    forgive,
    spend,
    spend_mail,
)
from skadi.deps import App, Db
from skadi.errors import NOTHING, ApiError

router = APIRouter(prefix="/api/v1/auth", tags=["auth"])


def _tokens(opened: Opened) -> Tokens | None:
    """Return the tokens of a phone."""
    if opened.refresh is None:
        return None
    seconds = int(ACCESS.total_seconds())
    return Tokens(access_token=opened.token, refresh_token=opened.refresh, expires_in=seconds)


@router.post("/register", status_code=202, responses=NOTHING)
def register(body: Registration, request: Request, app: App, db: Db) -> None:
    """Create an account. The reply is the same when the address already has one."""
    if not app.settings.registration_open:
        raise ApiError(403, "registration_closed", "Precisas de um convite de uma equipa.")
    spend_mail(request, app, db, body.email)
    accounts.register(app, db, body.email, body.alias, body.password)
    db.commit()


@router.post("/verify", status_code=204)
def verify(body: LinkToken, app: App, db: Db) -> None:
    """Prove an address with the token of a mail."""
    accounts.verify(app, db, body.token)
    db.commit()


@router.post("/login")
def login(body: Login, request: Request, response: Response, app: App, db: Db) -> SignedIn:
    """Sign in."""
    caller = caller_address(request, app.settings)
    pair = f"{body.email} {caller}"
    spend(app, db, LOGIN_IP, caller)
    spend(app, db, LOGIN_PAIR_HOUR, pair)
    spend(app, db, LOGIN_PAIR, pair)
    user = accounts.sign_in(app, db, body.email, body.password)
    forgive(app, db, LOGIN_PAIR, pair)
    forgive(app, db, LOGIN_PAIR_HOUR, pair)
    opened = open_session(app, db, user, body.client, body.device)
    db.commit()
    if body.client == "web":
        set_cookie(response, app.settings, opened.token)
    return SignedIn(tokens=_tokens(opened))


@router.post("/refresh")
def refresh(body: Refresh, app: App, db: Db) -> Tokens:
    """Exchange the refresh token of a phone for new tokens."""
    opened = rotate(app, db, body.refresh_token)
    tokens = _tokens(opened) if opened else None
    if tokens is None:
        raise ApiError(401, "unauthenticated", "Inicia sessão para continuar.")
    db.commit()
    return tokens


@router.post("/logout", status_code=204)
def logout(caller: Caller, response: Response, app: App, db: Db) -> None:
    """End this session."""
    db.delete(caller.session)
    db.commit()
    clear_cookie(response, app.settings)
