"""Enrollments, their order, and their costs."""

from datetime import timedelta

from skadi.catalog.facts import Facts
from skadi.season.budget_routes import Budget
from skadi.season.views import EnrollmentView, SeasonRace
from tests.calendar_kit import make_facts, make_window
from tests.kit import START, Town
from tests.people import Json
from tests.season import choose, join, rows


def _tiers() -> Facts:
    """Build a race whose price rises after ten days."""
    facts = make_facts()
    change, end = START + timedelta(days=10), START + timedelta(days=60)
    facts.enrollment_windows = [
        make_window(START - timedelta(days=1), change, "15.00", "1.ª fase"),
        make_window(change, end, "20.00", "2.ª fase"),
    ]
    for window in facts.enrollment_windows:
        window.federated_price_cents, window.insurance_cents = 1300, 250
    return facts


def test_the_price_is_kept_and_shared(town: Town) -> None:
    """The quote belongs to the day of the approval. The team pays half."""
    ana, rui = town.person("Ana"), town.person("Rui")
    team = town.team(ana, rui)
    half: Json = {"subsidy_kind": "percent", "subsidy_value": 50}
    race = choose(town, ana, team, _tiers(), half)
    mine = join(rui, race)
    assert (mine.quoted_price_cents, mine.team_share_cents) == (1750, 875)
    assert mine.today is not None
    assert (mine.today.next_price_cents, mine.today.insurance_cents) == (2250, 250)
    assert join(rui, race, federated=True).quoted_price_cents == 1300
    town.pass_time(days=12)
    ana.sign_in()
    path = f"{team}/enrollments/{mine.id}"
    row = ana.send("PATCH", path, {"status": "approved"}, EnrollmentView)
    assert (row.tier_name, row.quoted_price_cents) == ("2.ª fase", 1300)


def test_an_admin_corrects_the_amounts(town: Town) -> None:
    """A typed share stays until it is cleared."""
    ana = town.person("Ana")
    team = town.team(ana)
    race = choose(town, ana, team, _tiers(), {"subsidy_kind": "cap", "subsidy_value": 1000})
    path = f"{team}/enrollments/{join(ana, race).id}"
    body: Json = {"actual_price_cents": 1600, "team_share_cents": 400, "payment": "paid_by_team"}
    row = ana.send("PATCH", path, {**body, "bib": "112"}, EnrollmentView)
    assert (row.athlete_share_cents, row.bib) == (1200, "112")
    ana.send("PUT", race, {"subsidy_kind": "none"}, SeasonRace)
    assert rows(ana, race)["Ana"].team_share_cents == 400
    row = ana.send("PATCH", path, {"team_share_cents": None, "bib": ""}, EnrollmentView)
    assert (row.team_share_cents, row.bib, row.payment) == (0, None, "paid_by_team")


def test_the_budget_counts_approved_enrollments(town: Town) -> None:
    """By race and by athlete."""
    ana, rui = town.person("Ana"), town.person("Rui")
    team = town.team(ana, rui)
    race = choose(town, ana, team, _tiers(), {"subsidy_kind": "cap", "subsidy_value": 1000})
    join(ana, race)
    path = f"{team}/enrollments/{join(rui, race).id}"
    ana.send("PATCH", path, {"status": "approved"}, EnrollmentView)
    budget = ana.get(f"{team}/budget?year=2027", Budget)
    (total,) = budget.races
    assert (total.total_cents, total.team_cents, total.athlete_cents) == (1750, 1000, 750)
    assert total.pending_cents == 1000
    assert [item.name for item in budget.athletes] == ["Rui"]
