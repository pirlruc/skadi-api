"""Mail settings and push."""

import pytest

from kit import Town
from season import choose
from skadi.notices.push import is_push_service
from skadi.notices.settings_routes import ChannelsView

ADDRESS = "https://fcm.googleapis.com/fcm/send/abc"


def test_a_browser_that_is_gone_is_forgotten(town: Town) -> None:
    """The push service says so. A person can also ask for it."""
    ana, rui = town.person("Ana"), town.person("Rui")
    team = town.team(ana, rui)
    rui.call("POST", "/me/notices/browsers", {"address": ADDRESS}, 204)
    town.world.push_status = 410
    choose(town, ana, team)
    town.work()
    assert rui.get("/me/notices/settings", ChannelsView).browsers == 0
    ana.call("POST", "/me/notices/browsers", {"address": ADDRESS}, 204)
    rui.call("POST", "/me/notices/browsers/forget", {"address": ADDRESS}, 204)
    assert ana.get("/me/notices/settings", ChannelsView).browsers == 1
    ana.call("POST", "/me/notices/browsers/forget", {"address": ADDRESS}, 204)
    assert ana.get("/me/notices/settings", ChannelsView).browsers == 0


@pytest.mark.parametrize(
    ("address", "known"),
    [
        (ADDRESS, True),
        ("https://web.push.apple.com/x", True),
        ("http://fcm.googleapis.com/x", False),
        ("https://fcm.googleapis.com:8443/x", False),
        ("https://fcm.googleapis.com:x/", False),
        ("https://user@fcm.googleapis.com/x", False),
        ("https://fcm.googleapis.com.example.org/x", False),
        ("https://push.apple.com.example.org/x", False),
        ("https://127.0.0.1/x", False),
    ],
)
def test_only_push_services_are_called(address: str, known: bool) -> None:
    """Otherwise a person could make the server call any address."""
    assert is_push_service(address) is known
