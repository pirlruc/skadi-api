"""A job that cannot finish is given up, and a stack can turn the scheduler off."""

from dataclasses import replace

from sqlalchemy import select

from calendar_kit import make_facts
from kit import Town
from skadi.jobs.models import Job
from skadi.jobs.worker import PERIODS, run_one


def test_a_stack_can_turn_off_the_calendar_jobs(town: Town) -> None:
    """A smoke run must send nothing to an external service (APP-TEST-002)."""
    quiet = replace(town.app, settings=town.app.settings.model_copy(update={"catalog_sync": False}))
    town.world.calendar.put(make_facts(), town.world.now)
    while run_one(quiet):
        pass
    with town.app.sessions() as db:
        kinds = set(db.scalars(select(Job.kind)))
    assert kinds == set(PERIODS) - {"catalog", "catalog_review"}
    assert town.world.calendar.asked == []
