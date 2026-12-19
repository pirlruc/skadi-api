"""Find the series that an imported name means."""

from collections.abc import Iterable
from difflib import SequenceMatcher

from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from skadi.catalog.models import Race
from skadi.catalog.names import fold, series_name
from skadi.catalog.queries import visible
from skadi.teams.models import Team

_SURE = 0.93
_POSSIBLE = 0.6
_SHOWN = 3
# Words that many races share, so they prove nothing.
_COMMON = frozenset(
    {
        *("a", "as", "ao", "da", "das", "de", "do", "dos", "e", "em", "na", "no", "o", "os"),
        *("corrida", "trail", "prova", "km", "grande", "premio", "gp", "atletismo"),
    }
)


class Series(BaseModel):
    """A race over the years, as the catalog knows it."""

    series_key: str
    name: str
    municipality: str


class Suggestion(Series):
    """A series that may be the right one, from 0 to 1."""

    likeness: float


def known_series(db: Session, team: Team) -> list[Series]:
    """List the series in the catalog, each with its latest name."""
    races = db.scalars(select(Race).where(visible(team.id)).order_by(Race.start_date))
    latest = {race.series_key: race.facts for race in races}
    return [
        Series(series_key=key, name=facts.name, municipality=facts.municipality)
        for key, facts in latest.items()
    ]


def _likeness(wanted: str, series: Series) -> float:
    """Compare two names by their rare words and by their spelling."""
    found = fold(series.series_key)
    if wanted == found:
        return 1
    spelling = SequenceMatcher(None, wanted, found).ratio()
    ours, theirs = set(wanted.split()) - _COMMON, set(found.split()) - _COMMON
    if not ours or not theirs:
        return spelling * 0.9
    shared = len(ours & theirs) / min(len(ours), len(theirs))
    # Two towns can have a race with the same name, so equal words alone are not certain.
    return min(0.5 * spelling + 0.5 * shared, 0.99)


def suggest(name: str, series: Iterable[Series]) -> list[Suggestion]:
    """Return the most similar series, best first."""
    wanted = series_name(name)
    rated = [
        Suggestion(**item.model_dump(), likeness=round(_likeness(wanted, item), 3))
        for item in series
    ]
    good = [item for item in rated if item.likeness >= _POSSIBLE]
    return sorted(good, key=lambda item: (-item.likeness, item.series_key))[:_SHOWN]


def certain(suggestions: list[Suggestion]) -> str | None:
    """Return the series only when it is clearly the best one."""
    if not suggestions or suggestions[0].likeness < _SURE:
        return None
    best, *others = suggestions
    rivals = [item for item in others if item.likeness >= _SURE]
    return None if rivals and best.likeness < 1 else best.series_key
