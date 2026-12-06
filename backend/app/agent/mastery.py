"""Ước lượng mức nắm vững và bằng chứng thiếu skill nền, dùng chung cho gate và Rule-policy.

Ngưỡng là giá trị khởi đầu để thử trên dev (plan §10), chưa phải ngưỡng đã chốt.
"""
from __future__ import annotations

from collections.abc import Iterator, Mapping
from contextlib import contextmanager
from contextvars import ContextVar
from typing import Literal

from app.agent.decision import SkillState, StudentState

# Ngưỡng theo loại ước lượng. Plan §18.2: ngưỡng của Heuristic phải chọn riêng trên dev, không
# áp nguyên ngưỡng xác suất BKT. Hai bộ vẫn là giá trị khởi đầu, CHƯA chốt: sàng lọc trên bộ dev pilot
# (``research/evaluation/select_thresholds.py``) giữ nguyên chúng; good/ready mới có bằng chứng sàng
# lọc ban đầu, low chưa được phân biệt. Xem docs/implementation/evaluation/threshold-selection.v1.md §4.2.
# Cách so: thấp khi < low; tốt khi >= good; đủ để chuyển concept khi >= ready.
THRESHOLDS = {
    "bkt": {"low": 0.4, "good": 0.6, "ready": 0.8},
    "recent_ratio": {"low": 0.4, "good": 0.6, "ready": 0.8},
}
MIN_OBSERVATIONS_FOR_ESTIMATE = 2

# Ngưỡng đặt tạm cho một khối code (công cụ chọn ngưỡng trên dev); None là dùng THRESHOLDS.
_OVERRIDES: ContextVar[Mapping[str, Mapping[str, float]] | None] = ContextVar("mastery_thresholds", default=None)


@contextmanager
def thresholds_override(view: str, values: Mapping[str, float]) -> Iterator[None]:
    """Dùng ``values`` thay ``THRESHOLDS[view]`` trong khối ``with``. Không đổi ngưỡng của luồng dạy thật."""
    if set(values) != set(THRESHOLDS[view]):
        raise ValueError(f"thresholds for {view} need exactly {sorted(THRESHOLDS[view])}")
    token = _OVERRIDES.set({**(_OVERRIDES.get() or {}), view: dict(values)})
    try:
        yield
    finally:
        _OVERRIDES.reset(token)


def thresholds(view: str) -> Mapping[str, float]:
    overrides = _OVERRIDES.get()
    return overrides[view] if overrides and view in overrides else THRESHOLDS[view]

PrerequisiteEvidence = Literal["error_attributed", "probe_failed", "hypothesis", "low_estimate"]


def estimate(skill: SkillState | None, view: str = "bkt") -> tuple[float | None, int]:
    """Ước lượng mức nắm vững và số bằng chứng theo ``StudentState.mastery_view``.

    - ``bkt``: P(L) do BKT tính.
    - ``recent_ratio`` (Heuristic): tỷ lệ đúng của tối đa 5 observation độc lập gần nhất.
    - ``none`` (No-BKT): không có ước lượng; policy chỉ dùng bằng chứng của lượt hiện tại.
    """
    if skill is None:
        return None, 0
    if view == "bkt":
        return skill.p_mastery, skill.independent_observations
    if view == "recent_ratio" and skill.recent_independent:
        return sum(skill.recent_independent) / len(skill.recent_independent), len(skill.recent_independent)
    return None, skill.independent_observations


def threshold(s: StudentState, name: str) -> float:
    return thresholds(s.mastery_view)[name]


def standing(s: StudentState, skill_id: str) -> Literal["low", "good", "unknown"]:
    """Xếp một skill theo ước lượng hiện có: thấp, tốt, hoặc chưa đủ bằng chứng để nói."""
    value, n = estimate(s.skill(skill_id), s.mastery_view)
    if value is None or n < MIN_OBSERVATIONS_FOR_ESTIMATE:
        return "unknown"
    if value < threshold(s, "low"):
        return "low"
    return "good" if value >= threshold(s, "good") else "unknown"


def next_concept_open(s: StudentState, other_prerequisite_skill_ids: list[str]) -> bool:
    """Concept kế tiếp chỉ mở khi mọi skill nền khác của nó đã có ước lượng tốt."""
    return all(standing(s, skill_id) == "good" for skill_id in other_prerequisite_skill_ids)


def prerequisite_evidence(s: StudentState, skill_id: str) -> PrerequisiteEvidence | None:
    """Bằng chứng cho thấy học sinh có thể đang thiếu skill nền này (PRD FR08-AC3).

    Graph chỉ đưa ra ứng viên; muốn coi một prerequisite là điểm yếu thì phải có một trong:
    lỗi vừa chấm được quy cho skill đó, câu trả lời cho câu hỏi kiểm tra skill đó đã được xác
    minh là chưa đạt, một giả thuyết lỗi còn mở trên skill đó, hoặc ước lượng thấp từ lịch sử.
    Việc tutor đã hỏi kiểm tra mà chưa có câu trả lời được xác minh thì KHÔNG phải bằng chứng."""
    a = s.latest_assessment
    if a is not None and a.assessment_status == "verified_incorrect" and a.primary_skill_id == skill_id:
        return "error_attributed"
    if any(q.skill_id == skill_id and q.status == "not_demonstrated" for q in s.probes):
        return "probe_failed"
    if any(h.skill_id == skill_id and h.status in {"suspected", "supported"} for h in s.hypotheses):
        return "hypothesis"
    if standing(s, skill_id) == "low":
        return "low_estimate"
    return None


def probed(s: StudentState, skill_id: str) -> bool:
    """Đã hỏi kiểm tra skill này trên bài hiện tại chưa (bất kể kết quả)."""
    return any(q.skill_id == skill_id for q in s.probes)
