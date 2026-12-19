"""Teams, roles, and invitations."""

from pydantic import TypeAdapter

from skadi.auth.schemas import Me
from skadi.teams.member_routes import MemberView
from skadi.teams.routes import TeamView
from tests.kit import Town
from tests.people import Json, Person

MEMBERS = TypeAdapter(list[MemberView])


def _members(person: Person, team: str) -> dict[str, MemberView]:
    """Return the members by alias."""
    rows = MEMBERS.validate_json(person.call("GET", f"{team}/members").content)
    return {row.alias: row for row in rows}


def test_a_team_and_its_home(town: Town) -> None:
    """The creator is the admin, and only admins change the team."""
    ana, rui = town.person("Ana"), town.person("Rui")
    team = town.team(ana, rui)
    assert ana.get(team, TeamView).home_label == "Lisboa"
    body: Json = {"name": "Lobos", "home_label": "Porto", "home_lat": 41.15, "home_lon": -8.61}
    assert rui.refused("PUT", team, body) == "admin_only"
    assert ana.send("PUT", team, body, TeamView).home_lat == 41.15
    assert [own.role for own in rui.get("/auth/me", Me).teams] == ["athlete"]


def test_athletes_do_not_see_addresses(town: Town) -> None:
    """Members know each other by alias."""
    ana, rui = town.person("Ana"), town.person("Rui")
    team = town.team(ana, rui)
    assert _members(ana, team)["Rui"].email == "rui@example.org"
    assert _members(rui, team)["Ana"].email is None


def test_the_last_admin_stays(town: Town) -> None:
    """Somebody else has to become admin first."""
    ana, rui = town.person("Ana"), town.person("Rui")
    team = town.team(ana, rui)
    athlete: Json = {"role": "athlete"}
    assert ana.refused("PUT", f"{team}/members/{ana.id}", athlete, 409) == "last_admin"
    assert ana.refused("DELETE", f"{team}/members/{ana.id}", status=409) == "last_admin"
    ana.call("PUT", f"{team}/members/{rui.id}", {"role": "admin"}, 204)
    ana.call("DELETE", f"{team}/members/{ana.id}", status=204)
    assert ana.refused("GET", team, status=404) == "not_found"
    assert list(_members(rui, team)) == ["Rui"]


def test_athletes_can_only_remove_themselves(town: Town) -> None:
    """For others the member does not exist."""
    ana, rui = town.person("Ana"), town.person("Rui")
    team = town.team(ana, rui)
    assert rui.refused("DELETE", f"{team}/members/{ana.id}", status=404) == "not_found"
    rui.call("DELETE", f"{team}/members/{rui.id}", status=204)
    assert ana.refused("DELETE", f"{team}/members/{rui.id}", status=404) == "not_found"
