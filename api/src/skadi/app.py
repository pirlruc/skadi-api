"""The HTTP application."""

from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError

from skadi import __version__, health
from skadi.auth import hash_pool, me_routes, password_routes
from skadi.auth import routes as auth
from skadi.catalog import routes as races
from skadi.config import Settings
from skadi.deps import Context, get_context, make_context
from skadi.errors import (
    ApiError,
    on_api_error,
    on_invalid_body,
)
from skadi.history import routes as history
from skadi.middleware import BodyLimit, SecurityHeaders, Unhandled
from skadi.notices import feed_routes, settings_routes
from skadi.notices import routes as notices
from skadi.results import match_routes, name_routes, statistics_routes
from skadi.results import routes as results
from skadi.scoring import routes as scoring
from skadi.season import budget_routes, enrollment_routes, race_routes, signup_routes
from skadi.social import rating_routes, trip_routes, vote_routes
from skadi.teams import invitation_routes, member_routes
from skadi.teams import routes as teams
from skadi.vault import (
    audit_routes,
    envelope_routes,
    key_routes,
    own_routes,
    question_routes,
    team_routes,
)

_ROUTERS = (
    health.router,
    auth.router,
    password_routes.router,
    me_routes.router,
    teams.router,
    member_routes.router,
    invitation_routes.router,
    races.router,
    notices.router,
    settings_routes.router,
    feed_routes.router,
    race_routes.router,
    signup_routes.router,
    enrollment_routes.router,
    budget_routes.router,
    vote_routes.router,
    rating_routes.router,
    trip_routes.router,
    history.router,
    scoring.router,
    results.router,
    match_routes.router,
    name_routes.router,
    statistics_routes.router,
    own_routes.router,
    key_routes.router,
    envelope_routes.router,
    question_routes.router,
    team_routes.router,
    audit_routes.router,
)


def create_app(settings: Settings, context: Context | None = None) -> FastAPI:
    """Build the API."""
    app = FastAPI(
        title="skadi-api",
        version=__version__,
        openapi_url="/api/v1/openapi.json",
        docs_url=None,
        redoc_url=None,
    )
    shared = context or make_context(settings)
    hash_pool.POOL.configure(settings)
    app.dependency_overrides[get_context] = lambda: shared
    app.add_middleware(BodyLimit)
    app.add_middleware(Unhandled)
    app.add_middleware(SecurityHeaders)
    app.exception_handler(ApiError)(on_api_error)
    app.exception_handler(RequestValidationError)(on_invalid_body)
    for router in _ROUTERS:
        app.include_router(router)
    return app
