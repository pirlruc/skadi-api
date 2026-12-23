"""Errors as RFC 9457 problem documents, and the headers every reply carries."""

from fastapi import Request
from fastapi.exceptions import RequestValidationError
from pydantic import BaseModel
from starlette.datastructures import Headers, MutableHeaders
from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from skadi.logging import log

_HEADERS = {
    "cache-control": "no-store",
    "content-security-policy": "default-src 'none'; frame-ancestors 'none'",
    "referrer-policy": "no-referrer",
    "x-content-type-options": "nosniff",
}


# A reply whose body is `null`. The document says so, so the contract check can see inside it.
NOTHING: dict[int | str, dict[str, object]] = {
    202: {"content": {"application/json": {"schema": {"type": "null"}}}}
}


class Problem(BaseModel):
    """Body of every error reply. Clients branch on `code`, never on `title`."""

    title: str
    status: int
    code: str


class ApiError(Exception):
    """A refusal that the API reports with a stable code."""

    def __init__(self, status: int, code: str, title: str, retry_after: int | None = None) -> None:
        """Keep what the reply needs."""
        super().__init__(code)
        self.status = status
        self.code = code
        self.title = title
        self.retry_after = retry_after


def not_found() -> ApiError:
    """Build the reply for a row that is missing or belongs to another team."""
    return ApiError(404, "not_found", "Não encontrado.")


def problem(status: int, code: str, title: str, retry_after: int | None = None) -> JSONResponse:
    """Build a problem response."""
    body = Problem(title=title, status=status, code=code)
    headers = {"retry-after": str(retry_after)} if retry_after else None
    return JSONResponse(
        body.model_dump(), status, headers=headers, media_type="application/problem+json"
    )


def on_api_error(_request: Request, error: ApiError) -> JSONResponse:
    """Report a refusal."""
    return problem(error.status, error.code, error.title, error.retry_after)


def on_invalid_body(_request: Request, _error: RequestValidationError) -> JSONResponse:
    """Report an invalid request without repeating any submitted value."""
    return problem(422, "invalid_request", "O pedido não é válido.")


MAX_BODY = 4 * 1024 * 1024


class BodyLimit:
    """ASGI middleware that refuses a body above 4 MiB, by its header or while it is read."""

    def __init__(self, app: ASGIApp) -> None:
        """Keep the downstream app."""
        self._app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        """Forward one call, and answer 413 when the body is too large."""
        if scope["type"] != "http":
            await self._app(scope, receive, send)
            return
        declared = Headers(scope=scope).get("content-length", "0")
        refused = problem(413, "too_large", "O pedido é demasiado grande.")
        if declared.isdigit() and int(declared) > MAX_BODY:
            await refused(scope, receive, send)
            return
        seen, answered = 0, False

        async def counted() -> Message:
            """Read a part of the body. Past the limit, answer 413 and stop the reader."""
            nonlocal seen, answered
            message = await receive()
            seen += len(message.get("body", b""))
            if seen > MAX_BODY and not answered:
                answered = True
                await refused(scope, receive, send)
                return {"type": "http.disconnect"}
            return message

        async def watch(message: Message) -> None:
            """Drop what the app sends after the refusal."""
            if not answered:
                await send(message)

        await self._app(scope, counted, watch)


class Unhandled:
    """ASGI middleware that turns an unexpected error into a problem and logs only its type.

    The message of a database error holds the values of the row, so it never leaves this class.
    """

    def __init__(self, app: ASGIApp) -> None:
        """Keep the downstream app."""
        self._app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        """Forward one call, and answer 500 when it raises."""
        started = False

        async def watch(message: Message) -> None:
            """Remember that the reply has begun."""
            nonlocal started
            started = started or message["type"] == "http.response.start"
            await send(message)

        try:
            await self._app(scope, receive, watch)
        except Exception as error:
            log("unhandled_error", code=type(error).__name__)
            if scope["type"] == "http" and not started:
                reply = problem(500, "internal_error", "Algo correu mal.")
                await reply(scope, receive, send)


class SecurityHeaders:
    """ASGI middleware that adds the security headers to every HTTP reply."""

    def __init__(self, app: ASGIApp) -> None:
        """Keep the downstream app."""
        self._app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        """Forward one call and complete the headers of its reply."""

        async def complete(message: Message) -> None:
            """Add each header the route did not set itself."""
            if message["type"] == "http.response.start":
                headers = MutableHeaders(scope=message)
                for name, value in _HEADERS.items():
                    headers.setdefault(name, value)
            await send(message)

        await self._app(scope, receive, complete)
