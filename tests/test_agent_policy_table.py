"""Quét lưới trạng thái (FULL_GRID=1: 48.000 ca): Rule-policy qua gate, thực đơn đúng bảng chính sách."""
import itertools
import json
import os
from pathlib import Path
import sys

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
sys.path.insert(0, str(ROOT))
from app.agent.decision import ACTION_SPECS, DecisionIntent as I, PedagogicalAction as A, StudentState  # noqa: E402
from app.agent.gate import policy_gate  # noqa: E402
from app.agent.moves import find_move, legal_moves  # noqa: E402
from app.agent.rule_policy import rule_policy  # noqa: E402
from app.agent.tools import TurnContext  # noqa: E402
from research.agent.scenarios import merge  # noqa: E402

FIX = json.loads((ROOT / "contracts/agent/fixtures.v1.json").read_text(encoding="utf-8"))["student_state"]
SC = json.loads((ROOT / "contracts/agent/scenarios.dev.v1.json").read_text(encoding="utf-8"))
AID = FIX["latest_assessment"]["assessment_id"]
TARGET = "SK-E02-SOLVE"
UNKNOWN_CAUSE = {"assessment_status": "verified_incorrect", "primary_skill_id": TARGET, "diagnosis_status": "unknown",
                 "misconception_candidate": None}
NOT_GRADED = {"diagnosis_status": "unknown", "error_family": None, "misconception_candidate": None,
              "first_error_step": None}
HYPOTHESIS = {"hypothesis_id": "HYP-001", "misconception_id": "M_DIST_01", "skill_id": "SK-A02-DISTRIBUTE"}

ASSESSMENTS = {
    "none": (None, []),
    "unverified": ({"assessment_status": "unverified", **NOT_GRADED}, []),
    "unclear": ({"assessment_status": "needs_clarification", **NOT_GRADED}, []),
    "wrong_unknown": ({**UNKNOWN_CAUSE, "error_family": "transformation_error"}, []),
    "wrong_suspected": ({}, [{**HYPOTHESIS, "status": "suspected", "evidence_ids": [AID]}]),
    "wrong_supported": ({"diagnosis_status": "supported"}, [{**HYPOTHESIS, "status": "supported",
                                                              "evidence_ids": [AID, "earlier"]}]),
    "wrong_slip": ({**UNKNOWN_CAUSE, "error_family": "arithmetic_error"}, []),
    "correct": ({"assessment_status": "verified_correct", "primary_skill_id": TARGET, **NOT_GRADED}, []),
}
TRIGGERS = ["submit", "request_hint", "message", "pause", "resume"]
LAST_TUTOR_ACTIONS = [None, "diagnose", "minimal_hint", "conceptual_question", "scaffold"]
CONTEXTS = {
    "full": TurnContext.model_validate(SC["base_context"]),
    "no_content": TurnContext.model_validate(merge(SC["base_context"], {"retrieved": []})),
    "no_kg": TurnContext.model_validate(merge(SC["base_context"], {"edges": [], "next_concepts": [],
                                                                   "kg_enabled": False})),
}
FRAME = {"problem_id": "E03-P001", "opportunity_id": "77777777-7777-4777-8777-777777777777", "concept_id": "E03",
         "skill_id": "SK-E03-PRIMARY", "hint_level": 2}
GRID = list(itertools.product(TRIGGERS, ASSESSMENTS, range(5), (0, 6), (0, 2), LAST_TUTOR_ACTIONS,
                              (False, True), (False, True)))
STEP = 1 if os.environ.get("FULL_GRID") else 23  # 23 nguyên tố cùng nhau với kích thước các chiều: mẫu trải đều


def build(trigger, assessment, hint, support_turns, no_progress, last, in_branch, ready) -> StudentState:
    data = merge(FIX, {"trigger": trigger,
                       "support": {"hint_level": hint, "support_turns_on_node": support_turns,
                                   "no_progress_turns": no_progress},
                       "readiness": {"ready_to_advance": ready, "unmet": [] if ready else ["too_few_observations"]},
                       "return_stack": [FRAME] if in_branch else []})
    patch, hypotheses = ASSESSMENTS[assessment]
    if patch is None:
        data.update(latest_assessment=None, latest_submission=[], observation=None)
    else:
        data["latest_assessment"] = {**data["latest_assessment"], **patch}
    data["hypotheses"] = hypotheses
    turns = []
    if last:
        turns.append({"turn_id": "88888888-8888-4888-8888-888888888888", "actor": "tutor", "kind": "decision",
                      "action": last, "hint_level": hint})
    turns.append({"turn_id": FIX["turn_id"], "actor": "student",
                  "kind": trigger if trigger in {"pause", "resume", "message", "request_hint"} else "submit"})
    data["recent_turns"] = turns
    return StudentState.model_validate(data)


def policy_table(args, p) -> list[str]:
    """Bảng chính sách (pedagogical-decision.v1.md §6), viết lại độc lập với gate.py."""
    trigger, assessment, hint, support_turns, no_progress, last, in_branch, ready = args
    out = []
    if trigger == "pause" and (p.action, p.intent) != (A.END_SESSION, I.STUDENT_REQUEST):
        out.append("tạm dừng chỉ được kết thúc phiên")
    if assessment == "correct" and ACTION_SPECS[p.action].counts_as_assistance:
        out.append("vừa làm đúng thì không gợi ý, không chẩn đoán")
    if assessment == "correct" and in_branch and p.action not in {A.END_SESSION, A.CLARIFY} \
            and p.intent != I.RETURN_TO_PARENT:
        out.append("làm đúng bài nền thì quay về bài gốc")
    if p.action == A.DIAGNOSE and last == "diagnose":
        out.append("không hỏi chẩn đoán hai lượt liền")
    if p.action == A.DIAGNOSE and (trigger == "request_hint" or no_progress >= 2) and hint < 3:
        out.append("xin gợi ý thì tăng hỗ trợ, không hỏi chẩn đoán")
    if p.intent == I.DISTINGUISH_HYPOTHESIS and assessment == "wrong_supported":
        out.append("giả thuyết đã có bằng chứng thì không hỏi phân biệt nữa")
    if trigger == "submit" and assessment in {"unverified", "unclear"} and p.action not in {A.CLARIFY, A.END_SESSION}:
        out.append("bài chưa chấm được thì hỏi lại")
    if p.intent == I.RESOLVE_INPUT and assessment not in {"unverified", "unclear"}:
        out.append("chỉ hỏi lại bài làm khi bài chưa chấm được")
    if p.intent == I.RESTATE_TASK and trigger not in {"resume", "message"}:
        out.append("chỉ nhắc lại đề khi quay lại phiên hoặc nhắn tin")
    if p.intent == I.SESSION_GOAL_MET and not (assessment == "correct" and ready):
        out.append("chỉ đạt mục tiêu khi vừa làm đúng và đủ điều kiện")
    if p.intent == I.STUCK_LIMIT and not (support_turns >= 6 and assessment != "correct"):
        out.append("chỉ dừng vì kẹt khi đã hỗ trợ đủ 6 lượt mà chưa đúng")
    if p.intent == I.SYSTEM_FALLBACK:
        out.append("system_fallback dành cho hệ thống")
    if assessment.startswith("wrong") and hint >= 3 and p.action in {A.MINIMAL_HINT, A.CONCEPTUAL_QUESTION}:
        out.append("mức hint cao mà vẫn sai thì đổi cách hỗ trợ")
    if p.action == A.NEXT_PROBLEM and p.intent in {I.CONTINUE_PRACTICE, I.ADVANCE_DIFFICULTY, I.ADVANCE_CONCEPT,
                                                   I.RETURN_TO_PARENT} and assessment != "correct":
        out.append("chưa làm đúng thì không bỏ bài")
    if p.action == A.BACKTRACK and trigger == "resume":
        out.append("vừa quay lại phiên thì không ôn nền ngay")
    if (p.action in {A.MINIMAL_HINT, A.CONCEPTUAL_QUESTION, A.SCAFFOLD} and assessment.startswith("wrong")
            and (trigger == "request_hint" or no_progress >= 2) and p.hint_level < hint):
        out.append("xin thêm hỗ trợ thì không hạ mức gợi ý")
    return out


CASES = [args for i, args in enumerate(GRID) if i % STEP == 0]


def test_grid_sample_covers_every_value_of_every_dimension():
    for dim, values in enumerate([TRIGGERS, list(ASSESSMENTS), range(5), (0, 6), (0, 2), LAST_TUTOR_ACTIONS,
                                  (False, True), (False, True)]):
        assert {args[dim] for args in CASES} == set(values), dim


@pytest.mark.parametrize("ctx_name", sorted(CONTEXTS))
def test_policy_table_holds_on_the_state_grid(ctx_name):
    ctx = CONTEXTS[ctx_name]
    problems = []
    for args in CASES:
        state = build(*args)
        rule = rule_policy(state, ctx)
        gate = policy_gate(state, rule, ctx)
        if gate.status != "accepted":
            problems.append((args, "rule_policy bị gate từ chối", gate.violated_rules))
        moves = legal_moves(state, ctx)
        if not moves:
            problems.append((args, "thực đơn rỗng", None))
        if gate.status == "accepted" and find_move(moves, rule) is None:
            problems.append((args, "thực đơn thiếu nước của Rule-policy", f"{rule.action}/{rule.intent}"))
        for move in moves:
            if policy_gate(state, move.proposal, ctx).status != "accepted":
                problems.append((args, "nước đi không qua gate", move.move_id))
            for broken in policy_table(args, move.proposal):
                problems.append((args, broken, move.move_id))
        if gate.status == "accepted" and policy_table(args, rule):
            problems.append((args, "Rule-policy vi phạm bảng", policy_table(args, rule)))
    assert not problems, problems[:5]
