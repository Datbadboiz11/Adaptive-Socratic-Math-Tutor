"""AI judge validation and resume without paid API requests."""
import json
from pathlib import Path
import sys

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from scripts.retrieval.run_team40_ai_judge import run_batches
from research.retrieval.stage6.ai_judge import judge, paired_metrics, validate_batch
from app.llm.client import LLMCallFailed
from app.llm.fakes import FakeLLMClient


def test_relevance_requires_complete_unique_actual_items_and_strict_grades():
    items = [{"candidates": [{"id": "J1"}, {"id": "J2"}]}]
    valid = [{"id": "J1", "relevance": 2, "reason": "Trực tiếp"}, {"id": "J2", "relevance": 1, "reason": "Một phần"}]
    rows, usage = judge(FakeLLMClient([{"judgments": valid}]), "relevance", items)
    assert rows == valid and usage["model_id"] == "fake-llm"
    for bad in ([valid[0]], [valid[0], valid[0]], [{**valid[0], "relevance": True}, valid[1]]):
        with pytest.raises(ValueError):
            judge(FakeLLMClient([{"judgments": bad}]), "relevance", items)


def test_pair_needs_exact_labels_na_and_consistent_severe_flag():
    item = {"pair_id": "P1", "error_focus_applicable": False, "responses": {"A": "Gợi ý"}}
    scores = {"math_correct": 2, "error_focus": None, "learner_fit": 2, "elicits": 2, "no_reveal": 2, "clarity": 2}
    row = {"pair_id": "P1", "label": "A", "scores": scores, "serious_math_error": False, "reason": "Đúng mức"}
    assert validate_batch("pairs", [item], {"ratings": [row]}) == [row]
    for bad in ({**row, "label": "B"}, {**row, "serious_math_error": True},
                {**row, "scores": {**scores, "error_focus": 0}}):
        with pytest.raises(ValueError):
            validate_batch("pairs", [item], {"ratings": [bad]})
    raw = {"math_assessment": "correct", "learner_fit": 2, "elicits": 2, "no_reveal": 2, "clarity": 2,
           "reason": "Đúng mức"}
    client = FakeLLMClient([{"ratings": {"P1": {"A": raw}}}])
    grades, _ = judge(client, "pairs", [item])
    assert grades == [row]
    assert client.requests[0]["schema"]["properties"]["ratings"]["required"] == ["P1"]
    assert "error_focus" not in client.requests[0]["schema"]["$defs"]["without_error_focus"]["required"]
    expected = [{"pair_id": "P1", "configuration_by_label": {"A": "no_rag", "B": "full"}}]
    result = paired_metrics(expected, [row, {**row, "label": "B", "scores": {**scores, "no_reveal": 0}}])
    assert result["dimensions"]["no_reveal"]["full_minus_no_rag"] == -2
    assert result["severe_failures"] == {"full": 1, "no_rag": 0}


def test_resume_skips_saved_api_batches_and_rejects_changed_plan(tmp_path):
    batches = [("relevance", [{"candidates": [{"id": f"J{i}"}]}]) for i in (1, 2)]
    first = {"judgments": [{"id": "J1", "relevance": 2, "reason": "Trực tiếp"}]}
    second = {"judgments": [{"id": "J2", "relevance": 0, "reason": "Ngoài ý định"}]}
    with pytest.raises(LLMCallFailed):
        run_batches(tmp_path, {"model": "m"}, batches, FakeLLMClient([first, LLMCallFailed("RateLimitError", 0)]), 0)
    replay = FakeLLMClient([second])
    results, usages = run_batches(tmp_path, {"model": "m"}, batches, replay, 0)
    assert len(usages) == 2 and results["relevance"] == first["judgments"] + second["judgments"]
    assert json.loads(replay.requests[0]["input"]) == batches[1][1] and len(replay.requests) == 1
    with pytest.raises(ValueError, match="Resume must use the same inputs"):
        run_batches(tmp_path, {"model": "new"}, batches, FakeLLMClient(), 0)
