"""Errors as RFC 9457 problem documents."""

from fastapi import Request
from fastapi.exceptions import RequestValidationError
from pydantic import BaseModel
from starlette.responses import JSONResponse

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
