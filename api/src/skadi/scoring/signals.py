"""What the score knows about a race besides its facts."""

from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import date

from skadi.catalog.facts import Facts


@dataclass(frozen=True)
class Opinion:
    """What the team thinks of a race. Marks from -2 to 2 come from the admins."""

    priority: int = 0
    quality: int = 0
    # Average vote from 0 to 1, or nothing without votes.
    votes: float | None = None
    # Average rating from 1 to 5 of the series, or of the organizer.
    rating: float | None = None
    # Athletes of the team by year.
    attendance: Mapping[int, int] = field(default_factory=dict)


@dataclass(frozen=True)
class Subject:
    """A race as the criteria see it."""

    facts: Facts
    home: tuple[float, float]
    opinion: Opinion
    # Other races that the team chose.
    busy: frozenset[date] = frozenset()

    def clashes(self, days: int) -> bool:
        """Tell whether a chosen race is too close."""
        return any(abs((day - self.facts.start_date).days) <= days for day in self.busy)

    @property
    def price_eur(self) -> float | None:
        """Lowest known price."""
        return min((float(item.price_eur) for item in self.facts.enrollment_windows), default=None)
