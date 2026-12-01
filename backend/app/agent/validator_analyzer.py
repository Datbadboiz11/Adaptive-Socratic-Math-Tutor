"""Analyzer thật: chấm bài bằng validator SymPy + danh mục misconception của Member 1.

Thay ``StubAnalyzer``. Lớp này chỉ chuyển kết quả của ``app.math_validator`` sang ``AssessmentView``
mà Agent dùng, và xử lý các chỗ hai bên chưa thống nhất contract:

- ``error_family``: validator trả mã misconception (``M_DIST_01``) ở cả ``error_family`` lẫn
  ``misconception_candidate``. Agent cần họ lỗi (``distribution_error``, ``sign_error``...) để chọn
  cách hỗ trợ, nên tra bảng ``MISCONCEPTION_FAMILY`` bên dưới. Member 1 đã rà soát đối chiếu
  với ``MISCONCEPTION_CATALOG`` và ``registry.v2.json``, xác nhận chốt giữ nguyên 24 ánh xạ này
  để bảo toàn tương thích pipeline Agent.
- ``diagnosis_status="unverified"`` (validator) → ``"unknown"`` (Agent);
  ``misconception_candidate="unknown"`` → None.
- Bài chỉ ghi đáp án cuối và sai (validator báo ``reason_code="wrong_final_answer"`` kèm
  ``first_error_step=1``): Agent ghi ``final_answer_only=True`` và để trống bước sai, vì học sinh chưa
  viết bước nào để chỉ ra. Một dòng biến đổi sai (chưa phải đáp án) vẫn giữ số bước.
- Validator bỏ qua dòng đầu nếu đó là chép lại đề, nên số bước nó trả về lệch một so với bài làm.
  Agent đánh số theo các dòng không trống học sinh đã nộp, nên cộng bù lại.
"""
from __future__ import annotations

from collections.abc import Callable
import re
from uuid import UUID, uuid4

from app import math_validator
from app.agent.decision import AssessmentView, StudentState

ValidateFn = Callable[[dict, list[str]], dict]

# Mã misconception (Member 1) → (họ lỗi, skill bị ảnh hưởng). Skill None: dùng skill của bài.
# Họ lỗi "sign_error" thuộc nhóm lỗi sơ suất của Rule-policy (CARELESS_FAMILIES): khi skill đã
# thành thạo, lỗi dấu được xem là sơ suất thay vì thiếu kiến thức.
MISCONCEPTION_FAMILY: dict[str, tuple[str, str | None]] = {
    "M_SUB_01": ("sign_error", "SK-A01-EVALUATE"),
    "M_SUB_02": ("exponent_error", "SK-A01-EVALUATE"),
    "M_DIST_01": ("distribution_error", "SK-A02-DISTRIBUTE"),
    "M_DIST_02": ("sign_error", "SK-A02-DISTRIBUTE"),
    "M_LIKE_01": ("combine_terms_error", "SK-A03-COLLECT"),
    "M_LIKE_02": ("sign_error", "SK-A03-COLLECT"),
    "M_POLY_01": ("expansion_error", "SK-A04-PRIMARY"),
    "M_POLY_02": ("sign_error", "SK-A04-PRIMARY"),
    "M_SQUARE_01": ("identity_error", "SK-A05-PRIMARY"),
    "M_SQUARE_02": ("identity_error", "SK-A05-PRIMARY"),
    "M_DIFFSQ_01": ("sign_error", "SK-A06-PRIMARY"),
    "M_DIFFSQ_02": ("identity_error", "SK-A06-PRIMARY"),
    "M_FACTOR_01": ("factoring_error", "SK-A07-PRIMARY"),
    "M_FACTOR_02": ("factoring_error", "SK-A07-PRIMARY"),
    "M_GROUP_01": ("factoring_error", "SK-A08-PRIMARY"),
    "M_GROUP_02": ("sign_error", "SK-A08-PRIMARY"),
    "M_EQ_01": ("inverse_operation_error", None),
    "M_EQ_02": ("sign_error", None),
    "M_INV_01": ("inverse_operation_error", None),
    "M_SIGN_01": ("sign_error", None),
    # Lỗi phân phối trong lúc giải phương trình: gốc ở kỹ năng phân phối (A02).
    "M_EQ_DIST_01": ("distribution_error", "SK-A02-DISTRIBUTE"),
    "M_EQ_DIST_02": ("sign_error", "SK-A02-DISTRIBUTE"),
    "M_MODEL_01": ("modeling_error", None),
    "M_MODEL_02": ("modeling_error", None),
    "M_ZERO_01": ("root_loss_error", None),
    "M_ZERO_02": ("zero_product_error", None),
    "M_DOMAIN_01": ("condition_error", None),
    "M_DOMAIN_02": ("condition_error", None),
    "M_QUAD_01": ("root_loss_error", None),
    "M_QUAD_02": ("sign_error", None),
    "M_RAT_01": ("condition_error", None),
    "M_RAT_02": ("rational_simplification_error", None),
    "M_SYS_01": ("system_constraint_error", None),
    "M_SYS_02": ("sign_error", None),
    "M_INT_01": ("integer_sign_error", None),
    "M_INT_02": ("integer_sign_error", None),
    "M_FRAC_01": ("fraction_operation_error", None),
    "M_FRAC_02": ("fraction_operation_error", None),
    "M_FUNC_01": ("function_substitution_error", None),
    "M_FUNC_02": ("function_coefficient_error", None),
}

# Reviewed g2 tasks cover all 40 curriculum concepts. These task-scoped
# fallback diagnoses are emitted only after the validator proves a step
# incorrect; the concept's registered primary skill keeps Agent routing valid.
_G2_SKILL_FAMILY = {
    "N01": ("integer_sign_error", "SK-N01-SIGNED-ADD"),
    "N02": ("integer_sign_error", "SK-N02-SIGNED-MUL"),
    "N03": ("order_of_operations_error", "SK-N03-PRIMARY"),
    "N04": ("fraction_simplification_error", "SK-N04-FRACTION-VALUE"),
    "N05": ("fraction_comparison_error", "SK-N05-PRIMARY"),
    "N06": ("fraction_operation_error", "SK-N06-PRIMARY"),
    "N07": ("fraction_operation_error", "SK-N07-PRIMARY"),
    "N08": ("number_conversion_error", "SK-N08-PRIMARY"),
    "N09": ("exponent_error", "SK-N09-PRIMARY"),
    "N10": ("square_root_error", "SK-N10-PRIMARY"),
    "A01": ("mathematical_transformation_error", "SK-A01-EVALUATE"),
    "A02": ("mathematical_transformation_error", "SK-A02-DISTRIBUTE"),
    "A03": ("mathematical_transformation_error", "SK-A03-COLLECT"),
    "A04": ("mathematical_transformation_error", "SK-A04-PRIMARY"),
    "A05": ("mathematical_transformation_error", "SK-A05-PRIMARY"),
    "A06": ("mathematical_transformation_error", "SK-A06-PRIMARY"),
    "A07": ("mathematical_transformation_error", "SK-A07-PRIMARY"),
    "A08": ("mathematical_transformation_error", "SK-A08-PRIMARY"),
    "A09": ("rational_simplification_error", "SK-A09-PRIMARY"),
    "A10": ("rational_simplification_error", "SK-A10-PRIMARY"),
    "E01": ("inverse_operation_error", "SK-E01-EQUIVALENCE"),
    "E02": ("inverse_operation_error", "SK-E02-SOLVE"),
    "E03": ("modeling_error", "SK-E03-PRIMARY"),
    "E04": ("zero_product_error", "SK-E04-PRIMARY"),
    "E05": ("condition_error", "SK-E05-PRIMARY"),
    "E06": ("root_loss_error", "SK-E06-PRIMARY"),
    "E07": ("vieta_error", "SK-E07-PRIMARY"),
    "E08": ("system_constraint_error", "SK-E08-PRIMARY"),
    "E09": ("system_constraint_error", "SK-E09-PRIMARY"),
    "E10": ("inequality_operation_error", "SK-E10-PRIMARY"),
    "F01": ("function_substitution_error", "SK-F01-VALUE"),
    "F02": ("condition_error", "SK-F02-PRIMARY"),
    "F03": ("function_coefficient_error", "SK-F03-PRIMARY"),
    "F04": ("sign_error", "SK-F04-PRIMARY"),
    "F05": ("vertex_error", "SK-F05-VERTEX"),
    "F06": ("monotonicity_error", "SK-F06-PRIMARY"),
    "F07": ("sign_error", "SK-F07-PRIMARY"),
    "F08": ("exponent_error", "SK-F08-PRIMARY"),
    "F09": ("logarithm_error", "SK-F09-PRIMARY"),
    "F10": ("exponential_equation_error", "SK-F10-PRIMARY"),
}
# Mã dự phòng ``M_<concept>_G2`` chỉ nói bài sai, chưa phân loại được lỗi: Agent dùng họ lỗi và skill của nó
# nhưng không coi là misconception, nếu không mọi lần sai đều thành giả thuyết lỗi.
GENERIC_SUFFIX = "_G2"
for _concept_id, (_family, _skill_id) in _G2_SKILL_FAMILY.items():
    MISCONCEPTION_FAMILY[f"M_{_concept_id}_G2"] = (_family, _skill_id)
    if _concept_id in {"N02", "N03", "N04", "N05", "N06", "N08", "N09", "N10",
                       "A10", "E07", "E09", "E10", "F02", "F03", "F04", "F05",
                       "F06", "F07", "F08", "F09", "F10"}:
        MISCONCEPTION_FAMILY[f"M_{_concept_id}_SIGN"] = ("sign_error", _skill_id)


def _repeats_prompt(line: str, task: dict) -> bool:
    """Đúng phép so của validator (``math_validator.validate``) khi bỏ dòng chép lại đề: cùng cách
    chọn trường đề và cùng ``split_rows``, nên nhận cả đề dạng chuỗi lẫn danh sách phương trình."""
    prompt = (task.get("expression") if "expression" in task
              else task.get("equations", task.get("system", task.get("equation"))))
    try:
        squash = lambda text: [re.sub(r"\s", "", row) for row in math_validator.split_rows(text)]
        return squash(math_validator.normalize(line)) == squash(prompt)
    except Exception:
        return False


class ValidatorAnalyzer:
    """``task_for(problem_id)`` trả đề ở dạng validator đọc được (None nếu không có).
    ``validate`` mặc định chạy validator trong tiến trình con có giới hạn thời gian."""

    def __init__(self, task_for: Callable[[str], dict | None],
                 validate: ValidateFn = math_validator.validate_bounded,
                 new_id: Callable[[], UUID] = uuid4):
        self.task_for = task_for
        self.validate = validate
        self.new_id = new_id

    def __call__(self, state: StudentState, steps: list[str]) -> AssessmentView:
        lines = [line for line in steps if line.strip()]
        task = self.task_for(state.current.problem_id)
        if task is None:
            return AssessmentView(assessment_id=self.new_id(), assessment_status="unverified")
        raw = self.validate(task, lines).get("assessment", {})
        return self._view(raw, lines, task, state)

    def _view(self, raw: dict, lines: list[str], task: dict, state: StudentState) -> AssessmentView:
        status = raw.get("assessment_status", "unverified")
        if status not in {"verified_correct", "verified_incorrect", "needs_clarification"}:
            status = "unverified"
        if status != "verified_incorrect":
            skill = raw.get("primary_skill_id") if status == "verified_correct" else None
            return AssessmentView(assessment_id=self.new_id(), assessment_status=status,
                                  primary_skill_id=skill,
                                  unfinished=status == "unverified" and raw.get("reason_code") == "valid_partial")

        # The reviewed-task g2 validator reports the learner's original line
        # number, including a copied prompt. The legacy parser still reports
        # post-prompt indices and needs the compatibility offset here.
        offset = (1 if lines and _repeats_prompt(lines[0], task)
                  and raw.get("validator_version") != "g2-v1" else 0)
        candidate = raw.get("misconception_candidate")
        candidate = None if candidate in (None, "", "unknown") else candidate
        family, skill = MISCONCEPTION_FAMILY.get(candidate, (None, None)) if candidate else (None, None)
        if candidate is not None and candidate.endswith(GENERIC_SUFFIX):
            candidate = None  # mã dự phòng: chỉ biết họ lỗi, không phải một hiểu sai cụ thể
        skill = skill or raw.get("primary_skill_id") or state.current.target_skill_id
        step = raw.get("first_error_step")
        # Chỉ validator biết dòng duy nhất là đáp án cuối (x = ...) hay là một bước biến đổi.
        final_only = raw.get("reason_code") == "wrong_final_answer"
        return AssessmentView(
            assessment_id=self.new_id(), assessment_status="verified_incorrect",
            first_error_step=None if final_only or step is None else step + offset,
            primary_skill_id=skill, error_family=family, misconception_candidate=candidate,
            diagnosis_status="suspected" if candidate else "unknown", final_answer_only=final_only)
