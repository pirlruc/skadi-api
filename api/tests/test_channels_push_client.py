"""Mail settings and push."""

from kit import Town
from skadi.notices.push import http_push


def test_an_unknown_service_is_refused(town: Town) -> None:
    """The route applies the same check."""
    body = {"address": "https://example.org/push"}
    ana = town.person("Ana")
    assert b"unknown_push_service" in ana.post_json("/me/notices/browsers", body, 422)


def test_the_real_client_sends_an_empty_body(address: str) -> None:
    """The test server answers 501, because it has no POST."""
    send = http_push(resolve=lambda _host: ["127.0.0.1"], public_only=False)
    assert send(address, "vapid t=x, k=y") == 501
