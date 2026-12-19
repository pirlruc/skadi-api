"""Database engine and sessions."""

from collections.abc import Callable

from sqlalchemy import Engine, create_engine
from sqlalchemy.orm import Session, sessionmaker

from skadi.settings import Settings

Sessions = Callable[[], Session]


def make_engine(settings: Settings) -> Engine:
    """Create an engine that checks a pooled connection before it is used."""
    return create_engine(settings.database_url, pool_pre_ping=True)


def make_sessions(engine: Engine) -> Sessions:
    """Bind a session factory to an engine."""
    return sessionmaker(bind=engine, expire_on_commit=False)
