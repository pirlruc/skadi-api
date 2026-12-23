"""Database and client fixtures backed by the Compose Postgres service."""

# A fixture takes the name of the fixture it depends on.
# pylint: disable=redefined-outer-name

import os
from collections.abc import Iterator

import psycopg
import pytest
from alembic import command
from alembic.config import Config
from hypothesis import settings as hypothesis_settings
from psycopg import sql
from pydantic import SecretStr
from sqlalchemy import Engine, make_url, text

from skadi.app import create_app
from skadi.db import make_engine, make_sessions
from skadi.deps import Context
from skadi.settings import Settings
from tests.kit import Town, World
from tests.scene import Scene, make_scene
from tests.server import serve

# A fixed seed makes a failing example repeat on every run (PY-TEST-004).
hypothesis_settings.register_profile("ci", derandomize=True)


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


def _own_database(url: str) -> str:
    """Give each process of `pytest -n` a database of its own."""
    worker = os.environ.get("PYTEST_XDIST_WORKER")
    if worker is None:
        return url
    address = make_url(url)
    name = f"{address.database}_{worker}"
    plain = address.set(drivername="postgresql").render_as_string(hide_password=False)
    with psycopg.connect(plain, autocommit=True) as connection:
        for step in ("DROP DATABASE IF EXISTS {} WITH (FORCE)", "CREATE DATABASE {}"):
            connection.execute(sql.SQL(step).format(sql.Identifier(name)))
    return address.set(database=name).render_as_string(hide_password=False)


@pytest.fixture(scope="session")
def settings() -> Settings:
    """Settings of the test process."""
    url = _own_database(os.environ.get("DATABASE_URL") or _database_url())
    os.environ["DATABASE_URL"] = url
    return Settings(
        database_url=url,
        session_secret=SecretStr("s" * 32),
        audit_secret=SecretStr("a" * 32),
        public_url="https://testserver",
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
def town(clean: Engine, settings: Settings) -> Town:
    """Application with an empty database, a test clock, and a mailbox."""
    world = World()
    app = Context(
        settings, make_sessions(clean), world.send, world.calendar.fetch, world.push, world.clock
    )
    return Town(create_app(settings, app), app, world)


@pytest.fixture
def scene(town: Town) -> Scene:
    """Everything up to the decision to share."""
    return make_scene(town)


@pytest.fixture
def address() -> Iterator[str]:
    """Address of a server on this machine."""
    yield from serve()
