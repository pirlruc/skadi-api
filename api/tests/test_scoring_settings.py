"""Settings of the score, and the total."""

from datetime import date

import pytest
from hypothesis import given
from hypothesis import strategies as st
from pydantic import TypeAdapter

from skadi.scoring.presets import presets
from skadi.scoring.routes import Ranking
from skadi.scoring.rules import Scoring
from skadi.scoring.totals import total
from tests.calendar import make_facts
from tests.custom import cards
from tests.kit import START, Town
from tests.people import Json

PRESETS = TypeAdapter(list[Scoring])


def test_a_team_changes_its_settings(town: Town) -> None:
    """Settings can be tried before they are saved."""
    ana, rui = town.person("Ana"), town.person("Rui")
    team = town.team(ana, rui)
    road = PRESETS.validate_json(ana.call("GET", "/scoring/presets").content)[1]
    body = road.model_dump(mode="json")
    trial = ana.post_json(f"{team}/ranking/preview", body, 200)
    assert Ranking.model_validate_json(trial).scoring.preset == "road"
    assert rui.get(f"{team}/scoring", Scoring).preset == "trail"
    assert b"admin_only" in rui.put_json(f"{team}/scoring", body, 403)
    ana.put_json(f"{team}/scoring", body, 200)
    assert rui.get(f"{team}/scoring", Scoring) == road
    body["criteria"].append(body["criteria"][0])
    assert b"repeated_criterion" in ana.put_json(f"{team}/scoring", body, 422)


@given(st.lists(st.floats(0, 1), min_size=6, max_size=6), st.floats(0.1, 50), st.booleans())
def test_the_total_stays_in_range(parts: list[float], factor: float, clash: bool) -> None:
    """Multiplying every weight changes nothing when totals are out of 100."""
    scoring = presets()[0]
    first = total(scoring, parts, clash)
    assert 0 <= first <= 100
    for rule in scoring.criteria:
        rule.weight *= factor
    assert total(scoring, parts, clash) == pytest.approx(first, abs=0.11)
    scoring.normalize = False
    for rule in scoring.criteria:
        rule.weight = 0
    assert total(scoring, parts, clash) == 0


def test_opinions_reach_the_score(town: Town) -> None:
    """Votes count for the race, and ratings also for other races of the organizer."""
    ana = town.person("Ana")
    team = town.team(ana)
    old, new = make_facts("Antiga", date(2027, 1, 9)), make_facts("Nova")
    old.organizer_slug = new.organizer_slug = "clube-da-serra"
    for facts in (old, new, make_facts("Importada")):
        town.world.calendar.put(facts, START)
    town.sync()
    races = {card.name: card.id for card in cards(ana, team, "?first=2027-01-01")}
    before = {item.race_id: item.score.parts for item in ana.get(f"{team}/ranking", Ranking).items}
    best: Json = {"overall": 5}
    ana.call("PUT", f"{team}/races/{races['Antiga']}/ratings/me", best, 204)
    ana.call("PUT", f"{team}/races/{races['Nova']}/vote", {"value": 2}, 204)
    rows = [{"year": 2025, "name": "Importada", "athletes": 0, "rating": 5}]
    ana.post_json(f"{team}/history", {"rows": rows}, 204)
    after = {item.race_id: item.score.parts for item in ana.get(f"{team}/ranking", Ranking).items}
    quality, interest = 3, 4
    assert after[races["Nova"]][quality] > before[races["Nova"]][quality]
    assert after[races["Nova"]][interest] > before[races["Nova"]][interest]
    assert after[races["Importada"]][quality] > before[races["Importada"]][quality]
