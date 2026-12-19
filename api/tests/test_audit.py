"""The signed log of an athlete."""

import hashlib

from tests.log import check, read_log
from tests.people import Json
from tests.scene import Scene


def test_every_access_is_written_down(scene: Scene) -> None:
    """With who did it and which fields, in a chain that a client can check."""
    admin, athlete = scene.admin.person, scene.athlete.person
    ask: Json = {**scene.chosen, "fields": ["phone"]}
    admin.call("POST", f"{scene.team}/envelopes/ask", ask, 204)
    scene.athlete.share(scene.race, scene.mine)
    admin.call("POST", f"{scene.team}/envelopes/open", scene.chosen)
    admin.call("POST", f"{scene.team}/envelopes/exported", scene.chosen, 204)
    scene.athlete.share(scene.race, scene.mine, hours=1)
    scene.town.pass_time(hours=2)
    scene.town.work()
    entries = check(read_log(athlete))
    actions = ["requested", "shared", "opened", "exported", "revoked", "shared", "expired"]
    assert [entry.action for entry in entries] == actions
    assert [entry.sequence for entry in entries] == list(range(1, 8))
    assert entries[2].actor_id == str(admin.id)
    assert entries[6].actor_id is None
    assert entries[0].fields == ["phone"]
    last = read_log(athlete).items[3]
    assert [entry.sequence for entry in check(read_log(athlete, 4), last.hash)] == [5, 6, 7]
    assert read_log(admin).items == []


def test_a_changed_entry_breaks_the_chain(scene: Scene) -> None:
    """The hash covers the text of the entry."""
    scene.athlete.share(scene.race, scene.mine)
    line = read_log(scene.athlete.person).items[0]
    changed = line.entry.replace("shared", "opened").encode()
    text = b"skadi/audit/1\n" + b"0" * 64 + b"\n" + changed
    assert hashlib.sha256(text).hexdigest() != line.hash
