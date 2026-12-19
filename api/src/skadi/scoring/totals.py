"""Add up the criteria. A client repeats this with other weights to rank at once."""

from pydantic import BaseModel

from skadi.scoring.criteria import sub_score
from skadi.scoring.rules import Scoring
from skadi.scoring.signals import Subject


class Score(BaseModel):
    """The score of one race, with a part for each criterion in the order of the settings."""

    # From 0 to 1. Parts without facts have the value for unknown facts.
    parts: list[float]
    # Positions of the criteria without facts.
    unknown: list[int]
    clash: bool
    total: float


def score(scoring: Scoring, subject: Subject) -> Score:
    """Score a race."""
    found = [sub_score(rule, subject, scoring.clash_days) for rule in scoring.criteria]
    parts = [scoring.unknown if part is None else round(part, 4) for part in found]
    clash = subject.clashes(scoring.clash_days)
    return Score(
        parts=parts,
        unknown=[index for index, part in enumerate(found) if part is None],
        clash=clash,
        total=total(scoring, parts, clash),
    )


def total(scoring: Scoring, parts: list[float], clash: bool) -> float:
    """Return `sum(weight × part) − penalty`, out of 100 when normalized, and never below 0."""
    weights = [rule.weight for rule in scoring.criteria]
    points = sum(weight * part for weight, part in zip(weights, parts, strict=True))
    whole = sum(weights)
    if scoring.normalize and whole > 0:
        points = points * 100 / whole
    return round(max(points - (scoring.clash_penalty if clash else 0), 0), 1)
