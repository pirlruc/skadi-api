"""Compare names of races written by different people."""

import re
import unicodedata

_EDITION = re.compile(r"\b(?:(?:19|20)\d{2}|\d+(?:[aªoº]|\.ª|\.º)(?:\s+edicao)?|edicao)(?!\w)")


def fold(text: str) -> str:
    """Remove accents, case, and repeated spaces."""
    plain = unicodedata.normalize("NFD", text.casefold())
    kept = "".join(char for char in plain if unicodedata.category(char) != "Mn")
    return " ".join(kept.split())


def series_name(name: str) -> str:
    """Remove what changes from one year to the next."""
    words = re.sub(r"[^\w\s]", " ", _EDITION.sub(" ", fold(name)))
    return " ".join(words.split())
