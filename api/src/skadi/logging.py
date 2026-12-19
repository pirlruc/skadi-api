"""JSON logs. Only known-safe fields pass; the rest is replaced by a marker."""

import json
import logging
from datetime import UTC, datetime

REDACTED = "[redacted]"
# An allow list, because personal data can arrive under any name.
_SAFE = frozenset(
    {
        *("kind", "status", "count", "seconds", "code", "error"),
        *("job_id", "team_id", "race_id", "source"),
    }
)
_LOGGER = logging.getLogger("skadi")

type Field = str | int | float | None


def configure_logging() -> None:
    """Write one JSON document per line to standard error."""
    logging.basicConfig(format="%(message)s")
    _LOGGER.setLevel(logging.INFO)


def redact(fields: dict[str, Field]) -> dict[str, Field]:
    """Keep the fields on the allow list and hide the value of every other one."""
    return {name: value if name in _SAFE else REDACTED for name, value in fields.items()}


def log(event: str, **fields: Field) -> None:
    """Write one event. The event text is a constant, never a value from a request."""
    entry = {"timestamp": datetime.now(UTC).isoformat(), "event": event, **redact(fields)}
    _LOGGER.info(json.dumps(entry))
