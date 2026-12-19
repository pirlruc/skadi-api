"""Averages that skip what is not known."""


def blend(*parts: tuple[float, float | None]) -> float | None:
    """Average the known scores by their share."""
    known = [(share, score) for share, score in parts if score is not None and share > 0]
    whole = sum(share for share, _ in known)
    return sum(share * score for share, score in known) / whole if known else None
