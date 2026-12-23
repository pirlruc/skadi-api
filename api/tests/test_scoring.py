"""Criteria about the race itself, with fixed races."""

from datetime import date

import pytest

from skadi.scoring.presets import presets
from skadi.scoring.rules import Bracket, Custom, Proximity, Reputation
from tests.calendar_kit import make_distance, make_facts
from tests.criteria import part

PORTO = (41.1579, -8.6291)


def test_every_preset_adds_up_to_100() -> None:
    """The four presets are the ones of the documentation."""
    found = {scoring.preset: scoring for scoring in presets()}
    assert list(found) == ["trail", "road", "mixed", "youth"]
    for scoring in found.values():
        assert sum(rule.weight for rule in scoring.criteria) == 100
    assert [rule.weight for rule in found["trail"].criteria] == [35, 20, 15, 10, 10, 10]


def test_proximity() -> None:
    """Brackets or a smooth curve. Sintra is about 23 km from Lisboa."""
    brackets = [Bracket(km=250, score=0.3), Bracket(km=30, score=1)]
    rule = Proximity(id="a", label="P", weight=1, brackets=brackets, beyond=0.05)
    assert part(rule) == 1
    facts = make_facts()
    facts.latitude, facts.longitude = PORTO
    assert part(rule, facts) == 0.05
    facts.latitude = None
    assert part(rule, facts) is None
    curve = rule.model_copy(update={"mode": "decay", "half_km": 22.5})
    assert part(curve) == pytest.approx(0.5, abs=0.02)


def test_reputation() -> None:
    """Points add up to at most 1."""
    points = {"atrp_national_trail": 0.8, "ATRP": 0.4, "youth": 0.1, "itra_points": 0.2}
    rule = Reputation(id="a", label="C", weight=1, points=points)
    facts = make_facts()
    assert part(rule, facts) == 0
    facts.certifications = ["ATRP"]
    facts.distances[0].itra_points = 2
    assert part(rule, facts) == pytest.approx(0.6)
    facts.competitions = ["atrp_national_trail"]
    assert part(rule, facts) == 1


def test_a_flat_road_race_with_pacers() -> None:
    """Good for a personal best."""
    rule = Reputation(id="a", label="C", weight=1, points={"flat": 0.3, "pacers": 0.2})
    facts = make_facts()
    facts.event_type, facts.has_pacers = "road", True
    assert part(rule, facts) == pytest.approx(0.2)
    facts.distances = [make_distance(10, "10K", 40)]
    assert part(rule, facts) == pytest.approx(0.5)


@pytest.mark.parametrize(
    ("lists", "expected"),
    [
        ({}, 1),
        ({"districts": ["lisboa"], "months": [4]}, 1),
        ({"districts": ["Porto"]}, 0),
        ({"event_types": ["road"]}, 0),
        ({"months": [5]}, 0),
        ({"words": ["SERRA", "praia"]}, 1),
        ({"words": ["praia"]}, 0),
    ],
)
def test_custom(lists: dict[str, object], expected: float) -> None:
    """Every list that is not empty needs a match."""
    values = {"id": "a", "label": "X", "weight": 1, **lists}
    rule = Custom.model_validate(values)
    assert part(rule, make_facts(start=date(2027, 4, 11))) == expected
