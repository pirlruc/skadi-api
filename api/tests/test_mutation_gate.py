"""The mutation gate reads the floor of the profile and the counts of mutmut."""

from pathlib import Path

import pytest
from scripts import mutation_gate as gate

PROFILE = "doc_coverage: 95\nmutation_score_min: 70            # PY-TEST-005\n"


def test_the_floor_is_the_value_of_the_key() -> None:
    """A trailing comment does not matter."""
    assert gate.floor(PROFILE) == 70.0


@pytest.mark.parametrize(
    "text", ["doc_coverage: 95\n", "mutation_score_min: 170\n", "mutation_score_min: x\n"]
)
def test_a_missing_or_wrong_floor_fails(text: str) -> None:
    """The gate fails closed."""
    with pytest.raises(ValueError, match="mutation_score_min"):
        gate.floor(text)


def test_the_score_is_killed_over_all_decided_mutants() -> None:
    """Mutants that no test ran are not in the score."""
    assert gate.score(['{"killed": 3, "survived": 1, "no_tests": 9}']) == (75.0, 3, 1)


def test_the_parts_of_the_code_add_up() -> None:
    """Each part has its own stats file, and the score is over all of them."""
    stats = ['{"killed": 3, "survived": 1}', '{"killed": 1, "survived": 3}']
    assert gate.score(stats) == (50.0, 4, 4)


@pytest.mark.parametrize("text", ['{"killed": 0, "survived": 0}', '{"killed": "3"}', "{}"])
def test_a_score_without_mutants_fails(text: str) -> None:
    """No decided mutant is no score."""
    with pytest.raises(ValueError, match="killed and survived"):
        gate.score([text])


@pytest.mark.parametrize(("killed", "status"), [(7, 0), (6, 1)])
def test_the_exit_status_follows_the_floor(tmp_path: Path, killed: int, status: int) -> None:
    """A score at the floor passes, and one below fails."""
    stats = tmp_path / "stats.json"
    stats.write_text(f'{{"killed": {killed}, "survived": {10 - killed}}}', encoding="utf-8")
    profile = tmp_path / "profile.yml"
    profile.write_text(PROFILE, encoding="utf-8")
    assert gate.main(["--profile", str(profile), "--stats", str(stats)]) == status


def test_a_missing_file_fails(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """The reason is printed."""
    missing = str(tmp_path / "none")
    assert gate.main(["--profile", missing, "--stats", missing]) == 1
    assert "mutation gate" in capsys.readouterr().err
