"""Cách viết đúng thường gặp của học sinh phải được chấm đúng, viết sai vẫn bị bắt (llm-extraction.v1.md §12.6)."""
from functools import lru_cache
from pathlib import Path
import sys

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
from app.math_validator import validate  # noqa: E402
from app.member2_runtime import runtime_catalog  # noqa: E402


@lru_cache(maxsize=None)
def _problems():
    return {key[0]: item.private for key, item in runtime_catalog().items()}


def status(problem_id, *steps):
    return validate(_problems()[problem_id], list(steps))["assessment"]["assessment_status"]


@pytest.mark.parametrize("problem_id, steps", [
    ("D-N02-M2-ORIG02-P-01", ["(-13)*(-4) = 52"]),
    ("D-A01-M2-ORIG02-P-01", ["7*(-4) - 11 = -39"]),
    ("D-A01-M2-ORIG02-P-01", ["7*(-4) - 11 = -28 - 11 = -39"]),
    ("D-N10-M1-ORIG02-P-01", ["√324 = 18"]),
    ("D-F09-M3-ORIG01-P-01", ["log2(64) = 6"]),
    ("D-A04-M2-ORIG02-P-01", ["4x(3x-7) = 12x^2 - 28x"]),
    ("D-A07-M2-ORIG02-P-01", ["18x + 30 = 6(3x + 5)"]),
    ("D-N08-M2-ORIG02-P-01", ["13/40 = 0.325"]),
    ("D-E02-M1-ORIG02-P-01", ["7x = 44 - 9 = 35", "x = 5"]),
    ("D-E02-M1-ORIG02-P-01", ["x = 35/7 = 5"]),
    ("D-F05-M2-ORIG02-P-01", ["x = 18/6 = 3", "y = 3*9 - 54 + 7 = -20", "(3,-20)"]),
    ("D-F05-M2-ORIG02-P-01", ["(3; -20)"]),
    ("D-E07-M3-ORIG01-P-01", ["S=9, P=14"]),
    ("D-E04-M3-ORIG01-P-01", ["x = 6 hoặc x = -4"]),
    ("D-F02-M2-ORIG02-P-01", ["D = R∖{19}"]),
    ("D-N05-M2-ORIG02-P-05", ["45 / 105 = 45 / 105"]),
])
def test_common_correct_spellings_are_correct(problem_id, steps):
    assert status(problem_id, *steps) == "verified_correct"


@pytest.mark.parametrize("problem_id, steps", [
    ("D-N02-M2-ORIG02-P-01", ["(-13)*(-4) = 53"]),
    ("D-N02-M2-ORIG02-P-01", ["(-13)*(-4) = 52 = 53"]),
    ("D-A01-M2-ORIG02-P-01", ["7*(-4) - 11 = -28 + 11 = -39"]),
    ("D-N10-M1-ORIG02-P-01", ["√324 = 17"]),
    ("D-A04-M2-ORIG02-P-01", ["4x(3x-7) = 12x^2 - 7"]),
    ("D-A07-M2-ORIG02-P-01", ["18x + 30 = 6(3x + 6)"]),
    ("D-N08-M2-ORIG02-P-01", ["13/40 = 0.35"]),
    ("D-E02-M1-ORIG02-P-01", ["7x = 44 - 9 = 36", "x = 5"]),
    ("D-E02-M1-ORIG02-P-01", ["x = 35/7 = 6"]),
    ("D-F05-M2-ORIG02-P-01", ["(3; -21)"]),
    ("D-E04-M3-ORIG01-P-01", ["x = 6 hoặc x = 4"]),
])
def test_wrong_work_in_the_same_spellings_is_caught(problem_id, steps):
    assert status(problem_id, *steps) == "verified_incorrect"


@pytest.mark.parametrize("problem_id, steps", [
    ("D-N02-M2-ORIG02-P-01", ["52 = (-13)*(-4)"]),
    ("D-N02-M2-ORIG02-P-01", ["(-13)*(-4) = (-13)*(-4)"]),
    ("D-E07-M3-ORIG01-P-01", ["S=9, P=15"]),
    ("D-F02-M2-ORIG02-P-01", ["D = R∖{18}"]),
    ("D-F09-M3-ORIG01-P-01", ["log2(64) = 5"]),
])
def test_unfinished_or_wrong_spellings_are_never_correct(problem_id, steps):
    assert status(problem_id, *steps) != "verified_correct"


def test_every_reference_answer_with_spaces_or_chained_from_the_task_is_correct():
    from app.agent.approved_content import reference_answers
    chain_kinds = {"numeric", "evaluate", "polynomial", "factored_polynomial", "special_factoring"}
    failures = []
    for problem_id, problem in _problems().items():
        reference = reference_answers(problem_id)[0]
        spaced = " ".join(reference.replace(";", " ; ").replace("=", " = ").split())
        tries = [[spaced]]
        if problem["task"]["kind"] in chain_kinds:
            tries.append([f"{problem['task']['expression']} = {reference}"])
        failures += [(problem_id, steps) for steps in tries if status(problem_id, *steps) != "verified_correct"]
    assert failures == []
