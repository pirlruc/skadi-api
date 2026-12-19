"""Keep the amounts of an enrollment consistent."""

from datetime import datetime

from skadi.catalog.facts import Facts
from skadi.season.models import Enrollment, TeamRace
from skadi.season.pricing import quote, team_share


def price_of(row: Enrollment) -> int:
    """Return the price that was paid, or the quoted one before that."""
    if row.actual_price_cents is not None:
        return row.actual_price_cents
    return row.quoted_price_cents or 0


def athlete_share(row: Enrollment) -> int:
    """Return what is left for the athlete."""
    return max(price_of(row) - row.team_share_cents, 0)


def take_quote(row: Enrollment, facts: Facts, now: datetime) -> None:
    """Keep the price of this moment. Without an open phase the last one stays."""
    current = quote(facts, row.distance_id, now, row.federated)
    if current is not None:
        row.quoted_price_cents, row.tier_name = current.price_cents, current.tier_name


def share_cost(row: Enrollment, entry: TeamRace) -> None:
    """Apply the rule of the team unless an admin typed the share."""
    if not row.team_share_fixed:
        row.team_share_cents = team_share(entry.subsidy_kind, entry.subsidy_value, price_of(row))
