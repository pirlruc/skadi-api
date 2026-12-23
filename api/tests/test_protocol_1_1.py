"""The vectors of protocol 1.1, and the reference code that makes them."""

import json

from pydantic import TypeAdapter

import vectors
import vectors_1_1

_OBJECT = TypeAdapter(dict[str, object])


def test_the_committed_vectors_are_reproduced() -> None:
    """Every value equals the file. Only a signature is random."""
    built = json.dumps(vectors_1_1.build(), indent=2, ensure_ascii=False).splitlines()
    stored = vectors_1_1.TARGET.read_text(encoding="utf-8").splitlines()
    changed = [line.split(":")[0].strip() for line in set(built) ^ set(stored)]
    assert set(changed) <= {'"signature"'}


def test_version_1_is_untouched() -> None:
    """The first file still has the keys of version 1, and none of 1.1."""
    first = _OBJECT.validate_json(vectors.TARGET.read_bytes())
    assert set(first) == {"ids", "vault", "team_key", "envelope", "profile", "audit"}
