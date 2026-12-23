"""The score of a team over the catalog."""

from datetime import date

import pytest

from skadi.scoring.routes import Ranking
from skadi.season.views import EnrollmentView
from tests.calendar_kit import make_facts
from tests.kit import START, Town
from tests.season import choose, join


def _check_totals(found: Ranking) -> None:
    """Repeat the sum like a client does."""
    weights = [rule.weight for rule in found.scoring.criteria]
    for item in found.items:
        points = sum(w * p for w, p in zip(weights, item.score.parts, strict=True))
        assert item.score.total == pytest.approx(points, abs=0.06)


def test_the_nearest_known_race_wins(town: Town) -> None:
    """The total is the sum of the parts, which a client repeats with other weights."""
    ana = town.person("Ana")
    team = town.team(ana)
    far = make_facts("Trail do Gerês", date(2027, 6, 1))
    far.latitude, far.longitude = 41.73, -8.16
    town.world.calendar.put(far, START)
    town.world.calendar.put(make_facts(), START)
    rows = [{"year": year, "name": "Trail da Serra", "athletes": 6} for year in (2022, 2025)]
    town.sync()
    ana.post_json(f"{team}/history", {"rows": rows}, 204)
    found = ana.get(f"{team}/ranking", Ranking)
    best, other = found.items
    assert best.home_km == pytest.approx(22.6, abs=0.5)
    assert best.score.total > other.score.total
    _check_totals(found)
    labels = {rule.id: index for index, rule in enumerate(found.scoring.criteria)}
    assert best.score.parts[labels["attendance"]] == pytest.approx(0.25 + 0.375)
    assert other.score.unknown == []


def test_close_races_lose_points(town: Town) -> None:
    """A chosen race does not clash with itself."""
    ana = town.person("Ana")
    team = town.team(ana)
    choose(town, ana, team)
    town.world.calendar.put(make_facts("Outra", date(2027, 4, 15)), town.world.now)
    town.sync()
    items = {item.stage: item.score for item in ana.get(f"{team}/ranking", Ranking).items}
    assert not items["selected"].clash
    assert items[None].clash
    assert items["selected"].total - items[None].total >= 10


def test_finished_seasons_count_as_attendance(town: Town) -> None:
    """Nobody has to import a race that the team planned here."""
    ana = town.person("Ana")
    team = town.team(ana)
    race = choose(town, ana, team, make_facts(start=date(2027, 2, 1)))
    path = f"{team}/enrollments/{join(ana, race).id}"
    for status in ("approved", "enrolled"):
        ana.send("PATCH", path, {"status": status}, EnrollmentView)
    town.world.calendar.put(make_facts(start=date(2028, 2, 1)), town.world.now)
    town.pass_time(days=25)
    ana.sign_in()
    town.sync()
    (item,) = ana.get(f"{team}/ranking", Ranking).items
    assert item.score.parts[-1] == pytest.approx(0.5 / 4 + 0.5 / 8, abs=0.001)
