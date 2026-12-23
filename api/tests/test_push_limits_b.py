"""Where a push goes, and what one bad browser does to the others."""

from dataclasses import replace

from kit import Town
from skadi.notices.models import PushAddress
from skadi.notices.notify import deliver_push


def test_one_bad_browser_does_not_stop_the_others(town: Town) -> None:
    """Each browser is tried on its own, and a gone one is deleted (PY-CONC-003)."""
    ana = town.person("Ana")
    with town.app.sessions() as db:
        for number in (1, 2, 3):
            db.add(PushAddress(user_id=ana.id, address=f"https://fcm.googleapis.com/{number}"))
        db.commit()
    calls: list[str] = []

    def push(address: str, _header: str) -> int:
        calls.append(address)
        if address.endswith("/1"):
            raise OSError("down")
        return 410 if address.endswith("/2") else 201

    app = replace(town.app, push=push)
    with app.sessions() as db:
        deliver_push(app, db, {"user": str(ana.id)})
        db.commit()
        left = [row.address for row in db.query(PushAddress)]
    assert sorted(calls) == [f"https://fcm.googleapis.com/{number}" for number in (1, 2, 3)]
    assert sorted(left) == ["https://fcm.googleapis.com/1", "https://fcm.googleapis.com/3"]
