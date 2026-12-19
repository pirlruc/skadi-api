"""Write iCalendar documents (RFC 5545)."""

from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta

_LINE = 73


@dataclass(frozen=True)
class Appointment:
    """One entry: a whole day, or a moment."""

    uid: str
    title: str
    place: str
    link: str
    start: date | datetime
    changed_at: datetime


def _text(value: str) -> str:
    """Escape the characters that end a value."""
    for char in ("\\", ";", ","):
        value = value.replace(char, f"\\{char}")
    return " ".join(value.split())


def _stamp(moment: datetime) -> str:
    """Write a moment in UTC."""
    return moment.astimezone(UTC).strftime("%Y%m%dT%H%M%SZ")


def _when(start: date | datetime) -> list[str]:
    """Write the start and the end."""
    if isinstance(start, datetime):
        return [f"DTSTART:{_stamp(start)}", f"DTEND:{_stamp(start)}"]
    end = start + timedelta(days=1)
    return [f"DTSTART;VALUE=DATE:{start:%Y%m%d}", f"DTEND;VALUE=DATE:{end:%Y%m%d}"]


def _fold(line: str) -> str:
    """Break a line at 75 bytes without cutting a character in two."""
    parts, current = [], ""
    for char in line:
        if len((current + char).encode()) > _LINE:
            parts.append(current)
            current = ""
        current += char
    return "\r\n ".join([*parts, current])


def calendar(name: str, items: list[Appointment]) -> str:
    """Write a calendar."""
    lines = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//skadi-api//PT"]
    lines.append(f"X-WR-CALNAME:{_text(name)}")
    for item in items:
        lines += [
            "BEGIN:VEVENT",
            f"UID:{item.uid}@skadi",
            f"DTSTAMP:{_stamp(item.changed_at)}",
            *_when(item.start),
            f"SUMMARY:{_text(item.title)}",
            f"LOCATION:{_text(item.place)}",
            f"URL:{item.link}",
            "END:VEVENT",
        ]
    return "\r\n".join(_fold(line) for line in [*lines, "END:VCALENDAR"]) + "\r\n"
