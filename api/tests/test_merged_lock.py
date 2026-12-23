"""The lock of a merge follows the teams that join the race while it runs."""

from uuid import UUID

import pytest
from sqlalchemy.orm import Session

from kit import START
from merge_kit import id_of
from scene import Scene
from skadi.catalog import merge as merging
from skadi.season.models import TeamRace
from skadi.teams.queries import lock_team


def _entry(team_id: UUID, race_id: UUID) -> TeamRace:
    """A team that begins to consider the race."""
    return TeamRace(
        team_id=team_id,
        race_id=race_id,
        stage="candidate",
        deadline=None,
        distance_ids=[],
        subsidy_kind="none",
        subsidy_value=0,
        priority=0,
        quality=0,
        notes="",
        created_at=START,
    )


@pytest.mark.parametrize(("joining", "held"), [(1, True), (3, False)])
def test_the_lock_is_tried_again_and_then_given_up(
    scene: Scene, monkeypatch: pytest.MonkeyPatch, joining: int, held: bool
) -> None:
    """A team that joins during the lock is locked on the next pass. Three passes are the most."""
    town, race = scene.town, id_of(scene.race)
    teams = [UUID(town.team(town.person(f"T{n}")).removeprefix("/teams/")) for n in range(joining)]
    coming = iter(teams)
    real = lock_team

    def lock(db: Session, team_id: UUID) -> None:
        real(db, team_id)
        if (joined := next(coming, None)) is not None:
            db.add(_entry(joined, race))
            db.flush()

    monkeypatch.setattr(merging, "lock_team", lock)
    with town.app.sessions() as db:
        assert merging.lock_rows(db, [race]) is held
