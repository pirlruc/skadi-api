"""Who makes a request. Every protected route starts here."""

import hmac
from dataclasses import dataclass
from typing import Annotated

from fastapi import Depends, Request, Response

from skadi.auth.models import AuthSession, User
from skadi.auth.sessions import csrf_token, find_session
from skadi.deps import App, Db
from skadi.errors import ApiError
from skadi.settings import Settings

CSRF_HEADER = "x-csrf-token"
_SAFE_METHODS = frozenset({"GET", "HEAD", "OPTIONS"})


@dataclass(frozen=True)
class CallerInfo:
    """The signed-in user and the session of this request."""

    user: User
    session: AuthSession


def cookie_name(settings: Settings) -> str:
    """Return the cookie name. The prefix makes browsers insist on HTTPS and one host."""
    return "__Host-skadi" if settings.cookie_secure else "skadi"


def set_cookie(response: Response, settings: Settings, token: str) -> None:
    """Give a browser its session."""
    response.set_cookie(
        cookie_name(settings),
        token,
        max_age=30 * 24 * 3600,
        httponly=True,
        secure=settings.cookie_secure,
        samesite="strict",
    )


def clear_cookie(response: Response, settings: Settings) -> None:
    """Make a browser forget its session."""
    response.delete_cookie(
        cookie_name(settings), httponly=True, secure=settings.cookie_secure, samesite="strict"
    )


def _token(request: Request, settings: Settings) -> str:
    """Return the bearer token of a phone, or the cookie of a browser."""
    scheme, _, token = request.headers.get("authorization", "").partition(" ")
    if scheme.casefold() == "bearer":
        return token
    return request.cookies.get(cookie_name(settings), "")


def get_caller(request: Request, app: App, db: Db) -> CallerInfo:
    """Identify the caller."""
    found = find_session(app, db, _token(request, app.settings))
    if found is None:
        raise ApiError(401, "unauthenticated", "Inicia sessão para continuar.")
    session, user = found
    if session.client == "web" and request.method not in _SAFE_METHODS:
        sent = request.headers.get(CSRF_HEADER, "")
        if not hmac.compare_digest(sent.encode(), csrf_token(app.settings, session).encode()):
            raise ApiError(403, "csrf", "Atualiza a página e tenta outra vez.")
    return CallerInfo(user, session)


Caller = Annotated[CallerInfo, Depends(get_caller)]
