"""LLM extraction trong lượt nộp bài trên web: chỉ chạy khi bộ chấm bỏ qua một dòng có toán."""
from __future__ import annotations

import os
import re
from typing import Callable

from app.extraction.task_extractor import TaskExtractor, has_math
from app.llm.client import LLMDisabled, LLMSettings, OpenAIResponsesClient
from app.math_validator import validate_bounded

MODES = ("llm", "off")
_STEP_EVIDENCE = re.compile(r"^step:(\d+):")

# Thay được trong test.
client_factory: Callable[[LLMSettings], object] = OpenAIResponsesClient


def mode(env=os.environ) -> str:
    value = env.get("TUTOR_EXTRACTION", "llm").strip().lower()
    if value not in MODES:
        raise ValueError(f"TUTOR_EXTRACTION must be one of {MODES}")
    return value


def _extractor(state: dict) -> TaskExtractor | None:
    if mode() == "off" or not state.get("llm_allowed", True):
        return None
    try:
        return TaskExtractor(client_factory(LLMSettings.from_env()))
    except LLMDisabled:
        return None


def _on_raw_lines(assessment: dict, lines: list[int]) -> dict:
    """Đổi số bước trong kết quả chấm từ thứ tự đoạn đã tách về dòng học sinh đã viết."""
    def raw(step: int) -> int:
        return lines[step - 1] if 0 < step <= len(lines) else step

    out = dict(assessment)
    if out.get("first_error_step"):
        out["first_error_step"] = raw(out["first_error_step"])
    out["evidence"] = [_STEP_EVIDENCE.sub(lambda m: f"step:{raw(int(m.group(1)))}:", e)
                       for e in out.get("evidence") or []]
    return out


def _final_answer_disagrees(check, problem: dict, steps: list[str], checked: dict) -> bool:
    """Bước giữa bị chấm sai mà đáp án cuối đúng: thường là phép tính phụ bộ chấm không hiểu, không tin."""
    if checked["assessment"].get("assessment_status") != "verified_incorrect" or len(steps) < 2:
        return False
    return check(problem, steps[-1:])["assessment"].get("assessment_status") == "verified_correct"


def revalidate(state: dict, validation: dict, validate=None, extractor: TaskExtractor | None = None) -> dict:
    """Bài có dòng lẫn chữ mà bộ chấm bỏ qua: tách phép tính rồi chấm lại; không được thì giữ kết quả cũ."""
    steps = state.get("steps") or []
    unread = [i for i in validation.get("unread_lines") or [] if 0 < i <= len(steps)]
    if not any(has_math(steps[i - 1]) for i in unread):
        return validation
    extractor = extractor or _extractor(state)
    if extractor is None:
        return validation
    extraction = extractor(state["problem"].get("prompt", ""), steps)
    if extraction.status == "extracted":
        check = validate or validate_bounded
        checked = check(state["problem"], extraction.steps)
        if checked.get("worker_status"):
            extraction = extraction.rejected("validator_unavailable")
        elif len(extraction.steps) in (checked.get("unread_lines") or []):
            extraction = extraction.rejected("validator_unreadable")
        elif _final_answer_disagrees(check, state["problem"], extraction.steps, checked):
            extraction = extraction.rejected("final_answer_correct")
        else:
            return {**checked, "assessment": _on_raw_lines(checked["assessment"], extraction.lines),
                    "extraction": extraction.log()}
    return {**validation, "extraction": extraction.log()}
