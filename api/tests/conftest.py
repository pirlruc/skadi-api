"""Database and client fixtures backed by the Compose Postgres service."""

# A fixture takes the name of the fixture it depends on.
# pylint: disable=redefined-outer-name

import os
from collections.abc import Iterator

import psycopg
import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from pydantic import SecretStr
from sqlalchemy import Engine, text

from skadi.app import create_app
from skadi.db import make_engine
from skadi.settings import Settings


def _database_url() -> str:
    """Use DATABASE_URL, or the first host that accepts the test database.

    The hosted workflow runs pytest in a container, which reaches the port
    published by Compose as host.docker.internal.
    """
    for host in ("127.0.0.1", "host.docker.internal"):
        address = f"skadi:skadi@{host}:54331/skadi"
        try:
            with psycopg.connect(f"postgresql://{address}", connect_timeout=2):
                return f"postgresql+psycopg://{address}"
        except psycopg.Error:
            continue
    raise RuntimeError("start the test database: docker compose -f docker-compose.test.yml up")


@pytest.fixture(scope="session")
def settings() -> Settings:
    """Settings of the test process."""
    url = os.environ.setdefault("DATABASE_URL", _database_url())
    return Settings(
        database_url=url, session_secret=SecretStr("s" * 32), public_url="https://testserver"
    )


@pytest.fixture(scope="session")
def engine(settings: Settings) -> Iterator[Engine]:
    """Migrated database."""
    built = make_engine(settings)
    command.upgrade(Config("alembic.ini"), "head")
    yield built
    built.dispose()


@pytest.fixture
def clean(engine: Engine) -> Engine:
    """Database without rows."""
    with engine.begin() as connection:
        names = connection.execute(
            text(
                "SELECT quote_ident(tablename) FROM pg_tables "
                "WHERE schemaname = 'public' AND tablename <> 'alembic_version'"
            )
        ).scalars()
        tables = ", ".join(names)
        if tables:
            connection.execute(text(f"TRUNCATE {tables} RESTART IDENTITY CASCADE"))
    return engine


@pytest.fixture
def client(clean: Engine, settings: Settings) -> Iterator[TestClient]:  # pylint: disable=unused-argument
    """Client of a fresh application."""
    with TestClient(create_app(settings), base_url="https://testserver") as session:
        yield session
