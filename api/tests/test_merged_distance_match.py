"""A merge when the copies of the events are missing or stored, and how distances match."""

from calendar_kit import make_distance, make_facts
from skadi.catalog.merge_twins import twins


def test_distances_without_a_name_are_matched_by_length() -> None:
    """The same length within half a kilometre or five percent, else nothing."""
    old, new = make_facts(), make_facts()
    new.distances = [
        make_distance(25.4, "Maratona"),
        make_distance(12.9, "Curta"),
        make_distance(60.0, "Ultra"),
    ]
    found = twins(old, new)
    longest, short = old.distances
    assert found[longest.id] == new.distances[0].id
    assert found[short.id] is None
    renamed = make_facts()
    renamed.distances = [make_distance(12.2, "Rápida")]
    assert twins(old, renamed)[short.id] == renamed.distances[0].id
