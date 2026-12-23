"""Fail when the mutation score is below `mutation_score_min` of the guardrails profile.

The floor is PY-TEST-005.

The score is killed / (killed + survived), in percent, from `mutmut export-cicd-stats`.
"""

import argparse
import json
import re
import sys
from pathlib import Path
from typing import cast


class Options(argparse.Namespace):
    """The arguments."""

    profile: Path
    stats: list[Path]


_KEY = "mutation_score_min"


def floor(profile: str) -> float:
    """Read the floor from the text of the thresholds file.

    Args:
        profile: Text of `profile.thresholds.yml`.

    Returns:
        The floor in percent.

    Raises:
        ValueError: The key is missing or is not a number from 0 to 100.
    """
    found = re.search(rf"^{_KEY}:\s*([0-9.]+)\s*(?:#.*)?$", profile, re.MULTILINE)
    if not found or not 0 <= float(found.group(1)) <= 100:
        raise ValueError(f"the profile has no {_KEY} from 0 to 100")
    return float(found.group(1))


def counts(stats: str) -> tuple[int, int]:
    """Return the killed and survived counts of one stats file.

    Args:
        stats: Text of `mutmut-cicd-stats.json`.

    Returns:
        The killed and survived counts.

    Raises:
        ValueError: A count is missing.
    """
    data = cast("dict[str, object]", json.loads(stats))
    if not isinstance(data, dict):
        raise ValueError("the stats need whole killed and survived counts")
    killed, survived = data.get("killed"), data.get("survived")
    if not isinstance(killed, int) or not isinstance(survived, int):
        raise ValueError("the stats need whole killed and survived counts")
    return killed, survived


def score(stats: list[str]) -> tuple[float, int, int]:
    """Return the score in percent, and the killed and survived counts of all files.

    Args:
        stats: Text of each `mutmut-cicd-stats.json`, one for each part of the code.

    Returns:
        The score, killed, and survived.

    Raises:
        ValueError: A count is missing, or no mutant was killed or survived.
    """
    found = [counts(text) for text in stats]
    killed, survived = sum(one[0] for one in found), sum(one[1] for one in found)
    if killed + survived <= 0:
        raise ValueError("the stats need whole killed and survived counts, and at least one mutant")
    return 100.0 * killed / (killed + survived), killed, survived


def main(argv: list[str]) -> int:
    """Print the score and return 1 when it is below the floor.

    Args:
        argv: `--profile` path and one or more `--stats` paths.

    Returns:
        0 when the score meets the floor, else 1.
    """
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--profile", type=Path, required=True)
    parser.add_argument("--stats", type=Path, nargs="+", required=True)
    options = parser.parse_args(argv, namespace=Options())
    try:
        minimum = floor(options.profile.read_text(encoding="utf-8"))
        percent, killed, survived = score(
            [path.read_text(encoding="utf-8") for path in options.stats]
        )
    except (OSError, ValueError) as error:
        print(f"mutation gate: {error}", file=sys.stderr)
        return 1
    detail = f"killed={killed}, survived={survived}, floor={minimum}"
    print(f"Mutmut mutation score: {percent:.2f}% ({detail})")
    return 0 if percent >= minimum else 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
