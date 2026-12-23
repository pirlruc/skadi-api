"""Where a push goes, and what one bad browser does to the others."""

from skadi.notices import push as pushing

ADDRESS = "https://fcm.googleapis.com/fcm/send/abc"


def test_a_push_goes_only_to_a_public_address() -> None:
    """The name is resolved first, and an address that is not public is refused (PY-SEC-008)."""
    seen: list[str] = []

    def resolve(_host: str) -> list[str]:
        return seen or ["127.0.0.1"]

    send = pushing.http_push(resolve=resolve)
    assert send(ADDRESS, "vapid t=x, k=y") == pushing.REFUSED
    for private in ("10.1.2.3", "169.254.169.254", "::1", "fd00::1"):
        seen[:] = [private]
        assert send(ADDRESS, "vapid t=x, k=y") == pushing.REFUSED
    seen[:] = ["8.8.8.8", "10.0.0.1"]
    assert send(ADDRESS, "vapid t=x, k=y") == pushing.REFUSED


def test_a_push_does_not_read_the_reply_body(address: str) -> None:
    """Only the status counts, so a large reply costs nothing."""
    send = pushing.http_push(resolve=lambda _host: ["127.0.0.1"], public_only=False)
    assert send(address + "huge", "vapid t=x, k=y") == 501
