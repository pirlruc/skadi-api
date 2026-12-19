"""Criteria that depend only on the facts of the race and the home of the team.

Every function returns nothing when the facts are missing.
"""

from math import exp2

from skadi.catalog.names import fold
from skadi.scoring.geo import km_between
from skadi.scoring.groups import group_of, marks_of
from skadi.scoring.rules import Custom, Price, Proximity, Reputation, Variety
from skadi.scoring.signals import Subject


def home_km(subject: Subject) -> float | None:
    """Return how far the race is from the home of the team."""
    facts = subject.facts
    if facts.latitude is None or facts.longitude is None:
        return None
    return km_between(subject.home, (facts.latitude, facts.longitude))


def _proximity(rule: Proximity, subject: Subject) -> float | None:
    """Nearer is better."""
    km = home_km(subject)
    if km is None:
        return None
    if rule.mode == "decay":
        return exp2(-km / rule.half_km)
    steps = sorted(rule.brackets, key=lambda item: item.km)
    return next((item.score for item in steps if km <= item.km), rule.beyond)


def _reputation(rule: Reputation, subject: Subject) -> float:
    """Add the points of each championship and certificate."""
    return min(sum(rule.points.get(mark, 0) for mark in marks_of(subject.facts)), 1)


def _variety(rule: Variety, subject: Subject) -> float | None:
    """More kinds of distance are better."""
    distances = subject.facts.active_distances()
    if not distances:
        return None
    found = {group_of(item, subject.facts.event_type) for item in distances} & set(rule.groups)
    return rule.steps[min(len(found), len(rule.steps)) - 1] if found else 0


def cheap(subject: Subject, expensive_eur: float) -> float | None:
    """Fall from 1 for a free race to 0 for an expensive one."""
    price = subject.price_eur
    return None if price is None else max(1 - price / expensive_eur, 0)


def _custom(rule: Custom, subject: Subject) -> float:
    """Give everything when each list that is not empty has a match."""
    facts = subject.facts
    text = fold(f"{facts.name} {facts.municipality}")
    tests = (
        not rule.districts or fold(facts.district) in map(fold, rule.districts),
        not rule.event_types or facts.event_type in rule.event_types,
        not rule.months or facts.start_date.month in rule.months,
        not rule.words or any(fold(word) in text for word in rule.words),
    )
    return 1 if all(tests) else 0


def fact_score(
    rule: Proximity | Reputation | Variety | Price | Custom, subject: Subject
) -> float | None:
    """Score one of these criteria."""
    match rule:
        case Proximity():
            return _proximity(rule, subject)
        case Reputation():
            return _reputation(rule, subject)
        case Variety():
            return _variety(rule, subject)
        case Price():
            return cheap(subject, rule.expensive_eur)
        case Custom():
            return _custom(rule, subject)
