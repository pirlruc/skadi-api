"""Prices by date, and how a team and an athlete share them."""

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel

from skadi.catalog.distances import Window
from skadi.catalog.facts import Facts


class Quote(BaseModel):
    """The price at a moment. Amounts are in cents."""

    tier_name: str
    price_cents: int
    # Part of the price. Federated athletes have insurance from their license.
    insurance_cents: int
    ends_at: datetime
    # Price of the next phase, if there is one.
    next_price_cents: int | None

    def rises(self) -> bool:
        """Tell whether the next phase costs more."""
        return self.next_price_cents is not None and self.next_price_cents > self.price_cents


def _cents(window: Window, federated: bool) -> int:
    """Return the price of one phase, with insurance for athletes without a license."""
    if federated and window.federated_price_cents is not None:
        return window.federated_price_cents
    insurance = 0 if federated else window.insurance_cents or 0
    return round(window.price_eur * 100) + insurance


def _phases(facts: Facts, distance_id: UUID | None) -> list[Window]:
    """List the phases of a distance in order, or the common ones when it has none."""
    own = [item for item in facts.enrollment_windows if item.race_distance_id == distance_id]
    shared = [item for item in facts.enrollment_windows if item.race_distance_id is None]
    return sorted(own or shared, key=lambda item: (item.opens_at, item.closes_at))


def quote(facts: Facts, distance_id: UUID | None, now: datetime, federated: bool) -> Quote | None:
    """Return the price now, or nothing while no phase is open."""
    phases = _phases(facts, distance_id)
    for index, phase in enumerate(phases):
        if phase.opens_at <= now < phase.closes_at:
            later = [item for item in phases[index + 1 :] if item.closes_at > phase.closes_at]
            return Quote(
                tier_name=phase.phase_name,
                price_cents=_cents(phase, federated),
                insurance_cents=0 if federated else phase.insurance_cents or 0,
                ends_at=phase.closes_at,
                next_price_cents=_cents(later[0], federated) if later else None,
            )
    return None


def team_share(kind: str, value: int, price_cents: int) -> int:
    """Return what the team pays of a price."""
    if kind == "percent":
        return price_cents * value // 100
    return min(value, price_cents) if kind == "cap" else 0
