"""Sums, best times, and years."""

from datetime import date
from uuid import UUID

import pytest

from skadi.results.statistics import Performance, bests, standard_distance, totals
from skadi.results.statistics_routes import Statistics
from skadi.season.views import EnrollmentView
from tests.calendar_kit import make_facts
from tests.kit import Town
from tests.people import Json
from tests.season import choose, join

_ANA, _RUI = UUID(int=1), UUID(int=2)


def _run(
    km: float,
    seconds: int | None,
    kind: str = "road",
    ranks: tuple[int | None, int | None, int | None] = (None, None, None),
    outcome: str = "finished",
    user: UUID = _ANA,
) -> Performance:
    """Build a result."""
    day, race = date(2027, 1, 1), UUID(int=9)
    return Performance(
        user, f"n{user.int}", race, "Prova", day, kind, km, 100, outcome, seconds, ranks
    )


def test_totals() -> None:
    """Not starting is no failure, and the pace uses only road races."""
    items = [
        _run(10, 2400, ranks=(12, 3, 1)),
        _run(5, 1300, ranks=(2, 1, 1)),
        _run(25, 9000, "trail"),
        _run(50, None, "trail", outcome="dnf"),
        _run(10, None, outcome="dns"),
        _run(10, None, outcome="dns", user=_RUI),
    ]
    ana, rui = totals(items)
    assert (ana.finished, ana.km, ana.gain_m, ana.seconds) == (3, 40, 300, 12700)
    assert ana.road_pace == pytest.approx(3700 / 15)
    assert (ana.overall_podiums, ana.gender_podiums, ana.category_podiums) == (1, 2, 2)
    assert ana.dnf_rate == pytest.approx(0.25)
    assert (rui.finished, rui.road_pace, rui.dnf_rate) == (0, None, 0)


def test_best_times() -> None:
    """Only official distances on the road."""
    items = [
        _run(10, 2400),
        _run(10.05, 2390),
        _run(10, 2500),
        _run(9, 1000),
        _run(21.1, 5400, "trail"),
        _run(10, None, outcome="dnf"),
        _run(21.1, 5500, user=_RUI),
    ]
    assert [(best.distance, best.seconds) for best in bests(items)] == [("10K", 2390), ("HM", 5500)]


@pytest.mark.parametrize(
    ("km", "name"), [(5, "5K"), (21.1, "HM"), (42.2, "M"), (10.2, None), (15, None)]
)
def test_official_distances(km: float, name: str | None) -> None:
    """A small difference is a rounded length."""
    assert standard_distance(km) == name


def test_the_years_join_the_import_and_the_seasons(town: Town) -> None:
    """Only admins see what the team paid."""
    ana, rui = town.person("Ana"), town.person("Rui")
    team = town.team(ana, rui)
    terms: Json = {"subsidy_kind": "cap", "subsidy_value": 500}
    facts = make_facts(start=date(2027, 1, 20))
    race = choose(town, ana, team, facts, terms)
    path = f"{team}/enrollments/{join(rui, race).id}"
    for status in ("approved", "enrolled"):
        ana.send("PATCH", path, {"status": status}, EnrollmentView)
    rows = [{"year": 2023, "name": "Trail da Serra", "athletes": 6}]
    ana.post_json(f"{team}/history", {"rows": rows}, 204)
    town.pass_time(days=15)
    ana.sign_in()
    rui.sign_in()
    result: Json = {"distance_km": 12, "seconds": 5000, "elevation_gain_m": 400}
    rui.call("PUT", race.replace("/season/", "/races/") + "/results/me", result)
    found = ana.get(f"{team}/statistics", Statistics)
    years = [(item.year, item.races, item.starts, item.team_cents) for item in found.years]
    assert years == [(2023, 1, 6, 0), (2027, 1, 1, 500)]
    assert found.athletes[0].gain_m == 400
    assert rui.get(f"{team}/statistics", Statistics).years[1].team_cents is None
    assert ana.get(f"{team}/statistics?year=2026", Statistics).athletes == []
