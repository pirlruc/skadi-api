"""Score one criterion of a fixed race."""

from calendar_kit import make_facts
from skadi.catalog.facts import Facts
from skadi.scoring.criteria import sub_score
from skadi.scoring.rules import Criterion
from skadi.scoring.signals import Opinion, Subject

LISBOA = (38.7223, -9.1393)


def part(
    rule: Criterion, facts: Facts | None = None, opinion: Opinion | None = None
) -> float | None:
    """Score one criterion of a race near Lisboa."""
    subject = Subject(facts or make_facts(), LISBOA, opinion or Opinion())
    return sub_score(rule, subject, 6)
