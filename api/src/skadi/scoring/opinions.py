"""Collect what a team thinks about every race in a few queries."""

from collections import defaultdict
from datetime import date
from statistics import fmean
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from skadi.catalog.models import Race
from skadi.history.models import PastRace
from skadi.scoring.signals import Opinion
from skadi.season.models import Enrollment, TeamRace
from skadi.social.models import Rating, Vote

type Attendance = dict[str, dict[int, int]]


def attendance(db: Session, team_id: UUID, today: date) -> Attendance:
    """Count the athletes by series and year, from the import and from finished seasons."""
    found: defaultdict[str, dict[int, int]] = defaultdict(dict)
    imported = db.execute(
        select(PastRace.series_key, PastRace.year, func.sum(PastRace.athletes))
        .where(PastRace.team_id == team_id, PastRace.series_key.is_not(None))
        .group_by(PastRace.series_key, PastRace.year)
    )
    for key, year, count in imported:
        if key is not None:
            found[key][year] = int(count)
    seasons = db.execute(
        select(Race.series_key, Race.start_date, func.count())
        .join(TeamRace, TeamRace.race_id == Race.id)
        .join(Enrollment, Enrollment.team_race_id == TeamRace.id)
        .where(TeamRace.team_id == team_id, Race.start_date < today)
        .where(Enrollment.status.in_(("enrolled", "confirmed")))
        .group_by(Race.id)
    )
    for key, day, count in seasons:
        # The same year can be in both. The larger number is the complete one.
        found[key][day.year] = max(found[key].get(day.year, 0), count)
    return found


class Opinions:
    """The opinions of one team, ready to look up."""

    def __init__(self, db: Session, team_id: UUID, today: date) -> None:
        """Read everything once."""
        self._attendance = attendance(db, team_id, today)
        self._votes: defaultdict[UUID, list[int]] = defaultdict(list)
        for vote in db.scalars(select(Vote).where(Vote.team_id == team_id)):
            self._votes[vote.race_id].append(vote.value)
        self._by_series: defaultdict[str, list[float]] = defaultdict(list)
        self._by_organizer: defaultdict[str, list[float]] = defaultdict(list)
        for rating in db.scalars(select(Rating).where(Rating.team_id == team_id)):
            self._by_series[rating.series_key].append(rating.overall)
            if rating.organizer:
                self._by_organizer[rating.organizer].append(rating.overall)
        imported = select(PastRace).where(PastRace.team_id == team_id, PastRace.rating.is_not(None))
        for past in db.scalars(imported):
            if past.series_key is not None and past.rating is not None:
                self._by_series[past.series_key].append(past.rating)
        rows = db.scalars(select(TeamRace).where(TeamRace.team_id == team_id))
        self._decided = {row.race_id: row for row in rows}

    def _rating(self, race: Race, organizer: str | None) -> float | None:
        """Average the ratings of the series, or else of the organizer."""
        marks = self._by_series.get(race.series_key) or self._by_organizer.get(organizer or "")
        return fmean(marks) if marks else None

    def about(self, race: Race, organizer: str | None) -> Opinion:
        """Return the opinion about one race."""
        votes, row = self._votes.get(race.id), self._decided.get(race.id)
        return Opinion(
            priority=row.priority if row else 0,
            quality=row.quality if row else 0,
            votes=fmean(votes) / 2 if votes else None,
            rating=self._rating(race, organizer),
            attendance=self._attendance.get(race.series_key, {}),
        )

    def stage(self, race_id: UUID) -> str | None:
        """Return what the team decided about a race."""
        row = self._decided.get(race_id)
        return row.stage if row else None

    def chosen(self) -> set[UUID]:
        """Return the races of the season."""
        return {race_id for race_id, row in self._decided.items() if row.stage == "selected"}
