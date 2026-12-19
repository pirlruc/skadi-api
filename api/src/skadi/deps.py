"""Values that routes receive from the application."""

from collections.abc import Iterator
from dataclasses import dataclass
from typing import Annotated

from fastapi import Depends
from sqlalchemy.orm import Session

from skadi.db import Sessions
from skadi.settings import Settings


@dataclass(frozen=True)
class Context:
    """What one application instance shares between requests."""

    settings: Settings
    sessions: Sessions


def get_context() -> Context:
    """Stand for the context. `create_app` replaces this function with its own."""
    raise NotImplementedError


App = Annotated[Context, Depends(get_context)]


def get_db(app: App) -> Iterator[Session]:
    """Open a session for one request. Routes commit; an error rolls back."""
    with app.sessions() as session:
        yield session


Db = Annotated[Session, Depends(get_db)]
