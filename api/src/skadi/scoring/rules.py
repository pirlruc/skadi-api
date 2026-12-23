"""The settings of each criterion. A team can change every number."""

from typing import Annotated, Literal

from pydantic import Field

from skadi.fields import Body, Line

Share = Annotated[float, Field(ge=0, le=1)]
Weight = Annotated[float, Field(ge=0, le=1000)]
Kilometres = Annotated[float, Field(gt=0, le=5000)]
type Table = Annotated[dict[Line, Share], Field(max_length=60)]


class Rule(Body):
    """What every criterion has."""

    id: Annotated[str, Field(pattern=r"^[a-z0-9-]{1,40}$")]
    label: Line
    # Points. Zero switches the criterion off.
    weight: Weight


class Bracket(Body):
    """A score for races up to a distance."""

    km: Kilometres
    score: Share


class Proximity(Rule):
    """How near the race is to the home of the team."""

    kind: Literal["proximity"] = "proximity"
    mode: Literal["brackets", "decay"] = "brackets"
    brackets: Annotated[list[Bracket], Field(min_length=1, max_length=12)]
    beyond: Share = 0
    # With decay, the score halves after each of these distances.
    half_km: Kilometres = 60


class Reputation(Rule):
    """Championships, certificates, and what helps a personal best. The points add up to 1."""

    kind: Literal["reputation"] = "reputation"
    points: Table


class Variety(Rule):
    """How many kinds of distance the race offers, so different athletes can go together."""

    kind: Literal["variety"] = "variety"
    groups: Annotated[list[Line], Field(min_length=1, max_length=20)]
    # Score for one group, two groups, and so on. The last one counts for more groups.
    steps: Annotated[list[Share], Field(min_length=1, max_length=10)]


class Quality(Rule):
    """Opinions, age, documents, and services of the race."""

    kind: Literal["quality"] = "quality"
    ratings: Share = 0.4
    maturity: Share = 0.2
    documents: Share = 0.2
    logistics: Share = 0.2
    # Editions after which a race counts as mature.
    mature_after: Annotated[int, Field(ge=1, le=100)] = 10


class Interest(Rule):
    """What the team wants: votes, free dates, priority, and price."""

    kind: Literal["interest"] = "interest"
    votes: Share = 0.5
    spacing: Share = 0.25
    priority: Share = 0.25
    price: Share = 0
    # A race costs nothing at score 1, and this much at score 0.
    expensive_eur: Annotated[float, Field(gt=0, le=1000)] = 40


class Attendance(Rule):
    """How often and how many of the team went before."""

    kind: Literal["attendance"] = "attendance"
    editions: Share = 0.5
    athletes: Share = 0.5
    full_editions: Annotated[int, Field(ge=1, le=50)] = 4
    full_athletes: Annotated[float, Field(gt=0, le=500)] = 8
    # Each year back counts this much of the year after it. 1 treats all years alike.
    recency: Annotated[float, Field(gt=0, le=1)] = 1


class Price(Rule):
    """How cheap the race is."""

    kind: Literal["price"] = "price"
    expensive_eur: Annotated[float, Field(gt=0, le=1000)] = 30


class Custom(Rule):
    """A rule of the team. The race must match every list that is not empty."""

    kind: Literal["custom"] = "custom"
    districts: Annotated[list[Line], Field(max_length=30)] = []
    event_types: Annotated[list[Line], Field(max_length=6)] = []
    months: Annotated[list[Annotated[int, Field(ge=1, le=12)]], Field(max_length=12)] = []
    words: Annotated[list[Line], Field(max_length=20)] = []


_FINAL = (
    "Closed for v1: the list is final until the next major version, and a client may rely on it."
)
_KINDS = (
    "Each criterion has a `kind`. Closed for v1: the kinds are final until the next major version."
)

type Criterion = Annotated[
    Proximity | Reputation | Variety | Quality | Interest | Attendance | Price | Custom,
    Field(discriminator="kind"),
]


class Scoring(Body):
    """How a team ranks races."""

    preset: Annotated[Literal["trail", "road", "mixed", "youth", "own"], Field(description=_FINAL)]
    criteria: Annotated[list[Criterion], Field(min_length=1, max_length=20, description=_KINDS)]
    # Show totals out of 100, whatever the weights add up to.
    normalize: bool = True
    # Points to take away when another chosen race is this close.
    clash_days: Annotated[int, Field(ge=0, le=60)] = 6
    clash_penalty: Weight = 10
    # Score of a criterion when the facts are missing.
    unknown: Share = 0.3
