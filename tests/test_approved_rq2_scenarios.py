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


def test_every_case_changes_the_rule_decision_without_kg_or_bkt():
    rows = approved_rq2.sensitivity()
    assert all(r["full"] != r["no_kg"] or r["full"] != r["no_bkt"] for r in rows)
    assert sum(r["full"] != r["no_kg"] for r in rows) >= 20 and sum(r["full"] != r["no_bkt"] for r in rows) >= 15


def test_the_json_file_matches_its_source():
    assert approved_rq2.main(["--check"]) == 0
