"""Kinds of distance."""

from skadi.scoring.rules import Variety
from tests.calendar_kit import make_distance, make_facts
from tests.criteria import part


def test_variety() -> None:
    """Counts kinds of distance, not distances."""
    groups = ["walk", "trail_short", "trail_long", "ultra", "youth"]
    rule = Variety(id="a", label="D", weight=1, groups=groups, steps=[0.3, 0.6, 1])
    facts = make_facts()
    assert part(rule, facts) == 0.6
    facts.distances += [make_distance(13, "Trail Sprint"), make_distance(50, "Ultra")]
    facts.distances += [make_distance(8, "Caminhada"), make_distance(1, "Benjamins")]
    facts.distances[-1].is_youth = True
    assert part(rule, facts) == 1
    assert part(rule.model_copy(update={"groups": ["5k"]}), facts) == 0
    facts.distances = []
    assert part(rule, facts) is None


def test_road_distances() -> None:
    """Standard distances have a name, and others are named by length."""
    rule = Variety(id="a", label="D", weight=1, groups=["10k", "8k", "walk"], steps=[0.5, 1])
    facts = make_facts()
    facts.event_type, facts.distances = "road", [make_distance(8)]
    assert part(rule, facts) == 0.5
    facts.event_type = "walk"
    assert part(rule, facts) == 0.5
