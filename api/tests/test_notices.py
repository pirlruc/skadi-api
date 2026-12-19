"""Messages in the app and by mail."""

from skadi.notices.routes import NoticePage
from skadi.season.views import EnrollmentView, SeasonRace
from tests.kit import Town
from tests.season import choose, join


def test_people_hear_once(town: Town) -> None:
    """A second save of the same terms is not news. The admin who saved hears nothing."""
    ana, rui = town.person("Ana"), town.person("Rui")
    team = town.team(ana, rui)
    race = choose(town, ana, team)
    ana.send("PUT", race, {"notes": "Boleias às 7h"}, SeasonRace)
    page = rui.get("/me/notices", NoticePage)
    assert (page.unread, [item.kind for item in page.items]) == (1, ["race_selected"])
    assert "Trail da Serra" in page.items[0].text
    assert ana.get("/me/notices", NoticePage).items == []
    town.work()
    mail = town.world.mails[-1]
    assert mail.to == "rui@example.org"
    assert race.replace("teams", "equipas").replace("season", "provas") in mail.text
    rui.call("POST", "/me/notices/read", {"until": town.world.now.isoformat()}, 204)
    assert rui.get("/me/notices", NoticePage).unread == 0


def test_each_step_is_told(town: Town) -> None:
    """Also when the same state comes back later. A mail about a deleted race is dropped."""
    ana, rui = town.person("Ana"), town.person("Rui")
    team = town.team(ana, rui)
    path = f"{team}/enrollments/{join(rui, choose(town, ana, team)).id}"
    for status in ("approved", "interested", "approved"):
        town.pass_time(minutes=1)
        ana.send("PATCH", path, {"status": status}, EnrollmentView)
    kinds = [item.kind for item in rui.get("/me/notices", NoticePage).items]
    assert kinds == ["approved", "approved", "race_selected"]
    rui.call("POST", "/auth/me/delete", {"password": "uma palavra comprida"}, 204)
    sent = len(town.world.mails)
    town.work()
    assert len(town.world.mails) == sent
