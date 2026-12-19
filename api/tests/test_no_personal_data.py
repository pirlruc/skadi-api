"""Marked personal data must not appear anywhere on the server."""

import logging

import pytest
from sqlalchemy import Engine, select

from skadi.logging import configure_logging
from skadi.tables import metadata
from tests.people import Json
from tests.scene import Scene
from tests.vaults import DETAILS


def _dump(engine: Engine) -> str:
    """Return every row of every table as text."""
    with engine.connect() as connection:
        rows = [
            str(row)
            for table in metadata.sorted_tables
            for row in connection.execute(select(table))
        ]
    return "\n".join(rows)


def test_both_ways_to_share_leave_no_trace(
    scene: Scene, clean: Engine, caplog: pytest.LogCaptureFixture
) -> None:
    """Looks in the database, the mails, and the logs while envelopes exist and after."""
    configure_logging()
    caplog.set_level(logging.DEBUG)
    places: list[str] = []
    admin = scene.admin.person
    ask: Json = {**scene.chosen, "fields": ["full_name"]}
    scene.athlete.save_vault()
    scene.athlete.share(scene.race, scene.mine)
    admin.call("POST", f"{scene.team}/envelopes/ask", ask, 204)
    places.append(_dump(clean))
    scene.athlete.share(scene.race, scene.mine)
    admin.call("POST", f"{scene.team}/envelopes/open", scene.chosen)
    places.append(_dump(clean))
    scene.town.pass_time(days=3)
    scene.town.work()
    places.append(_dump(clean))
    places.extend(mail.text + mail.subject for mail in scene.town.world.mails)
    places.append(caplog.text)
    assert "opened" in places[2] and "job done" in places[-1]
    for value in DETAILS.values():
        assert not [place for place in places if value in place]
