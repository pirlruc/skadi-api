"""A sports-scraper API that exists only in memory."""

from dataclasses import dataclass, field
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from uuid import UUID, uuid4

from skadi.catalog.client import SourceDown, SourceMissing
from skadi.catalog.distances import Distance, Window
from skadi.catalog.facts import Facts
from skadi.catalog.source import Change, Elevation


def make_distance(km: float = 25.0, name: str = "Trail Longo", gain: int | None = 900) -> Distance:
    """Build a distance."""
    return Distance(id=uuid4(), name=name, distance_km=km, elevation_gain_m=gain)


def make_window(opens: datetime, closes: datetime, euros: str, name: str = "1.ª fase") -> Window:
    """Build a price phase for every distance."""
    return Window(
        id=uuid4(), phase_name=name, opens_at=opens, closes_at=closes, price_eur=Decimal(euros)
    )


def make_facts(name: str = "Trail da Serra", start: date = date(2027, 4, 11)) -> Facts:
    """Build a trail race near Lisboa with two distances and one price phase."""
    opens = datetime(2027, 1, 1, tzinfo=UTC)
    return Facts(
        name=name,
        event_type="trail",
        sub_discipline="trail",
        district="Lisboa",
        municipality="Sintra",
        latitude=38.8,
        longitude=-9.38,
        start_date=start,
        series_key=name.casefold(),
        distances=[make_distance(), make_distance(12.0, "Trail Curto", 400)],
        enrollment_windows=[make_window(opens, opens + timedelta(days=60), "18.00")],
    )


@dataclass
class Calendar:
    """The races it knows, when each one changed, and what it was asked."""

    races: dict[UUID, Facts] = field(default_factory=dict)
    changed_at: dict[UUID, datetime] = field(default_factory=dict)
    news: list[Change] = field(default_factory=list)
    asked: list[str] = field(default_factory=list)
    works: bool = True

    def put(self, facts: Facts, now: datetime, ident: UUID | None = None) -> UUID:
        """Publish a race or a new version of it."""
        key = ident or uuid4()
        self.races[key], self.changed_at[key] = facts, now
        return key

    def merge(self, gone: UUID, keep: UUID, now: datetime) -> None:
        """Say that two events are one: the first no longer exists, and the change names it."""
        self.races.pop(gone, None)
        self.changed_at.pop(gone, None)
        self.report(keep, "merged", now, old=str(gone))

    def report(self, ident: UUID, kind: str, now: datetime, new: str = "", old: str = "") -> None:
        """Add an entry to the change feed."""
        entry = Change(
            id=uuid4(),
            event_id=ident,
            change_type=kind,
            old_value=old,
            new_value=new,
            detected_at=now,
        )
        self.news.append(entry)

    def fetch(self, path: str, params: dict[str, str]) -> bytes:
        """Answer like the real API, one entry per page."""
        self.asked.append(path)
        if not self.works:
            raise SourceDown("ConnectError")
        lists = {"/events": self._known, "/events/changes": self._recent}
        return _page(lists[path](params), params) if path in lists else self._one(path)

    def _known(self, params: dict[str, str]) -> list[str]:
        """List the races that changed since a moment."""
        since = datetime.fromisoformat(params.get("updated_since", "2000-01-01T00:00:00+00:00"))
        return [f'{{"id": "{key}"}}' for key, at in self.changed_at.items() if at >= since]

    def _recent(self, params: dict[str, str]) -> list[str]:
        """List the news since a moment."""
        since = datetime.fromisoformat(params["since"])
        return [item.model_dump_json() for item in self.news if item.detected_at >= since]

    def _one(self, path: str) -> bytes:
        """Return one race or one height profile."""
        if path.endswith("/elevation"):
            return Elevation(samples=[(0, 100), (12.5, 480)]).model_dump_json().encode()
        found = self.races.get(UUID(path.removeprefix("/events/")))
        if found is None:
            raise SourceMissing("404")
        return found.model_dump_json().encode()


def _page(items: list[str], params: dict[str, str]) -> bytes:
    """Return one entry and the cursor of the next one."""
    at = int(params.get("cursor", "0"))
    cursor = f'"{at + 1}"' if at + 1 < len(items) else "null"
    return f'{{"items": [{"".join(items[at : at + 1])}], "next_cursor": {cursor}}}'.encode()
