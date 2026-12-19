"""JSON logs. Only known-safe fields pass; the rest is replaced by a marker."""

import logging

import structlog
from structlog.typing import EventDict, Processor, WrappedLogger

REDACTED = "[redacted]"
# An allow list, because personal data can arrive under any name.
_SAFE = frozenset(
    {
        *("event", "level", "timestamp", "kind", "status", "count", "seconds", "code", "error"),
        *("job_id", "team_id", "race_id", "source"),
    }
)


def redact(_logger: WrappedLogger, _method: str, event: EventDict) -> EventDict:
    """Keep the fields on the allow list and hide the value of every other one."""
    return {key: value if key in _SAFE else REDACTED for key, value in event.items()}


def configure_logging() -> None:
    """Install the JSON logger."""
    processors: list[Processor] = [
        redact,
        structlog.processors.add_log_level,
        structlog.processors.TimeStamper(fmt="iso", utc=True),
        structlog.processors.JSONRenderer(),
    ]
    structlog.configure(
        processors=processors,
        wrapper_class=structlog.make_filtering_bound_logger(logging.INFO),
    )


def get_logger() -> structlog.stdlib.BoundLogger:
    """Return the process logger."""
    return structlog.stdlib.get_logger()
