"""Bộ test bổ sung cho RQ2 (research/scenarios/approved_rq2.py)."""
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
sys.path.insert(0, str(ROOT))
from research.scenarios import approved_dev, approved_rq2  # noqa: E402


def test_every_case_is_a_test_case_without_draft_labels():
    cases = approved_rq2.dataset().scenarios
    assert len(cases) == 30 and len({s.scenario_id for s in cases}) == 30
    assert all(s.split == "test" and (s.labels is None or s.labels.test_ready) for s in cases)


def test_no_problem_family_is_shared_with_dev():
    assert approved_rq2.leaks(approved_dev.dataset(), approved_rq2.dataset()) == []


def test_cases_change_the_rule_decision_without_kg_or_bkt():
    rows = approved_rq2.sensitivity()
    # Chọn với rule-policy-0.6.0; từ 0.7.0 (G32) các ca concept kế còn thiếu bằng chứng nền không còn khác.
    same = {r["scenario_id"] for r in rows if r["full"] == r["no_kg"] and r["full"] == r["no_bkt"]}
    assert same == {"RQ2-02", "RQ2-06", "RQ2-07", *(f"RQ2-{n:02d}" for n in range(9, 15))}
    assert sum(r["full"] != r["no_kg"] for r in rows) >= 13 and sum(r["full"] != r["no_bkt"] for r in rows) >= 15


def test_the_json_file_matches_its_source():
    assert approved_rq2.main(["--check"]) == 0
