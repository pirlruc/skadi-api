"""Types of request fields that several routes share."""

from typing import Annotated

from pydantic import BaseModel, Field

# No control characters, which break mails, exports, and calendars, and no space at the ends.
_LINE = r"^[^\s\p{C}]([^\p{C}]*[^\s\p{C}])?$"


class Body(BaseModel, extra="forbid"):
    """Base of request bodies. An unknown field is an error."""


# The mail with the link proves an address, so the pattern only catches typing errors.
Address = Annotated[str, Field(max_length=254, pattern=r"^[^@\s<>,;]+@[^@\s<>,;]+\.[^@\s<>,;]+$")]
Password = Annotated[str, Field(min_length=12, max_length=256)]
Line = Annotated[str, Field(max_length=120, pattern=_LINE)]
Latitude = Annotated[float, Field(ge=-90, le=90)]
Longitude = Annotated[float, Field(ge=-180, le=180)]
Secret = Annotated[str, Field(min_length=1, max_length=256)]
