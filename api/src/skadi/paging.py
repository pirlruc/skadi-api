"""Pages of a list. A cursor is opaque to clients: it only says where the next page starts."""

import base64
import binascii
import re
from dataclasses import dataclass
from typing import Annotated

from fastapi import Depends, Query

from skadi.errors import ApiError

MOST = 500
Limit = Annotated[int, Query(ge=1, le=MOST, description="Items on the page.")]
Cursor = Annotated[
    str | None,
    Query(max_length=40, description="Where the page starts, from the header X-Next-Cursor."),
]
NEXT_HEADER = {
    "X-Next-Cursor": {
        "description": "Cursor of the next page. It is missing on the last page.",
        "schema": {"type": "string"},
    }
}
_PREFIX = "o"
_DIGITS = re.compile(r"^[0-9]{1,9}$")


def encode(offset: int) -> str:
    """Write the cursor of the page that starts at an offset."""
    return base64.urlsafe_b64encode(f"{_PREFIX}{offset}".encode()).decode().rstrip("=")


def decode(cursor: str | None) -> int:
    """Read a cursor. A text that the service did not write is refused."""
    if cursor is None:
        return 0
    try:
        text = base64.urlsafe_b64decode(cursor + "=" * (-len(cursor) % 4)).decode("ascii")
    except (binascii.Error, UnicodeDecodeError, ValueError):
        raise ApiError(422, "invalid_cursor", "Esta página não existe.") from None
    if not text.startswith(_PREFIX) or not _DIGITS.match(text[1:]):
        raise ApiError(422, "invalid_cursor", "Esta página não existe.")
    return int(text[1:])


@dataclass(frozen=True)
class Page:
    """Which part of a list a request asks for."""

    limit: int
    offset: int


def page_of(limit: Limit = MOST, cursor: Cursor = None) -> Page:
    """Read the query of a page."""
    return Page(limit, decode(cursor))


Paging = Annotated[Page, Depends(page_of)]


def cut[T](items: list[T], paging: Page) -> tuple[list[T], str | None]:
    """Return one page of a list and the cursor of the next one."""
    end = paging.offset + paging.limit
    return items[paging.offset : end], encode(end) if end < len(items) else None
