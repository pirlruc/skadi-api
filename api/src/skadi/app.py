"""The HTTP application."""

from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError

from skadi import __version__, health
from skadi.db import make_engine, make_sessions
from skadi.deps import Context, get_context
from skadi.errors import ApiError, SecurityHeaders, on_api_error, on_invalid_body
from skadi.settings import Settings

_ROUTERS = (health.router,)


def create_app(settings: Settings) -> FastAPI:
    """Build the API."""
    app = FastAPI(
        title="skadi-api",
        version=__version__,
        openapi_url="/api/v1/openapi.json",
        docs_url=None,
        redoc_url=None,
    )
    context = Context(settings, make_sessions(make_engine(settings)))
    app.dependency_overrides[get_context] = lambda: context
    app.add_middleware(SecurityHeaders)
    app.exception_handler(ApiError)(on_api_error)
    app.exception_handler(RequestValidationError)(on_invalid_body)
    for router in _ROUTERS:
        app.include_router(router)
    return app
