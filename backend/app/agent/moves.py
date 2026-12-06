"""Thực đơn nước đi của lượt: mọi nước dựng từ state/context và lọc bằng policy_gate; Agent chọn một."""
from __future__ import annotations

from dataclasses import dataclass

from pydantic import ValidationError

from app.agent.decision import (
    ACTION_PRIORITY, ACTION_SPECS, MAX_SUPPORT_TURNS_PER_NODE, DecisionIntent, DecisionProposal,
    EvidenceKind, EvidenceRef, PedagogicalAction, StudentState,
)
from app.agent.gate import (
    ACTIVE_HYPOTHESIS, RAISE_ACTIONS, asks_for_help, last_tutor_action, policy_gate,
)
from app.agent.mastery import next_concept_open, prerequisite_evidence, probed, standing
from app.agent.rule_policy import _pick_content, _pick_problem, rule_policy
from app.agent.tools import ProblemRef, TurnContext

MOVES_VERSION = "moves-0.3.0"
# Skill nền chưa có bằng chứng chỉ được hỏi kiểm tra từ mức hint này (plan §10).
PROBE_UNCHECKED_FROM_HINT_LEVEL = 3
CANDIDATE_REASON = "Nước đi hợp lệ do hệ thống dựng."

A, I = PedagogicalAction, DecisionIntent

# Loại nội dung mỗi action/intent được trích (giống Rule-policy).
CONTENT_TYPES: dict[tuple[PedagogicalAction, DecisionIntent | None], tuple[frozenset[str], ...]] = {
    (A.MINIMAL_HINT, None): (frozenset({"hint"}),),
    (A.CONCEPTUAL_QUESTION, None): (frozenset({"question"}), frozenset({"hint"})),
    (A.SCAFFOLD, I.DECOMPOSE_STEP): (frozenset({"example", "template", "hint"}),),
    (A.SCAFFOLD, I.ANALOGOUS_EXAMPLE): (frozenset({"example", "template", "explanation"}),),
    (A.SCAFFOLD, I.EXPLAIN_CONCEPT): (frozenset({"explanation", "example", "template"}),),
}


# --------------------------------------------------------------------------- prerequisite

def prerequisite_chains(s: StudentState, ctx: TurnContext) -> dict[str, list[str]]:
    """Skill nền trong hai tầng của concept đang học, kèm chuỗi cạnh ngắn nhất (G05); bỏ concept đã ghé."""
    branch = {s.current.concept_id} | {f.concept_id for f in s.return_stack}
    edges = sorted((e for e in ctx.edges if e.source_concept_id not in branch), key=lambda e: e.edge_id)
    direct = [e for e in edges if e.target_concept_id == s.current.concept_id]
    paths = [[e] for e in direct] + [[first, second] for first in direct for second in edges
                                     if second.target_concept_id == first.source_concept_id]
    chains: dict[str, list[str]] = {}
    for path in paths:  # đường một cạnh đứng trước nên được giữ
        edge_ids = [e.edge_id for e in path]
        reached = ctx.prerequisite_chain(edge_ids, s.current.concept_id) or {}
        for skill_id in path[-1].source_skill_ids:
            if reached.get(skill_id) == len(path):
                chains.setdefault(skill_id, edge_ids)
    return chains


def probe_candidates(s: StudentState, chains: dict[str, list[str]], stuck: bool) -> list[dict]:
    """Skill nền chưa lộ điểm yếu đáng hỏi kiểm tra (ước lượng thấp, hoặc chưa có bằng chứng ở mức hint cao)."""
    a = s.latest_assessment
    if a is None or a.assessment_status != "verified_incorrect" or stuck or s.trigger == "pause":
        return []
    high = s.support.hint_level >= PROBE_UNCHECKED_FROM_HINT_LEVEL
    # Vừa hỏi chẩn đoán (G22), hoặc học sinh xin hỗ trợ ở mức hint thấp (G23): không hỏi kiểm tra.
    if last_tutor_action(s) == A.DIAGNOSE or (asks_for_help(s) and not high):
        return []

    def worth(skill_id: str) -> bool:
        evidence = prerequisite_evidence(s, skill_id)
        unchecked = evidence is None and standing(s, skill_id) == "unknown"
        return not probed(s, skill_id) and (evidence == "low_estimate" or (high and unchecked))

    return [{"skill_id": skill_id, "edge_ids": chains[skill_id]} for skill_id in sorted(chains) if worth(skill_id)]


def is_stuck(s: StudentState) -> bool:
    a = s.latest_assessment
    solved = a is not None and a.assessment_status == "verified_correct"
    return s.support.support_turns_on_node >= MAX_SUPPORT_TURNS_PER_NODE and not solved


# --------------------------------------------------------------------------- thực đơn

@dataclass(frozen=True)
class Move:
    move_id: str
    proposal: DecisionProposal

    def describe(self, ctx: TurnContext, s: StudentState | None = None) -> dict:
        """Mô tả gửi Agent; có ``s`` thì kèm hypothesis_status và support_change (raise/same/lower)."""
        p = self.proposal
        out: dict = {"move_id": self.move_id, "action": p.action.value, "intent": p.intent.value,
                     "hint_level": p.hint_level, "target_skill_id": p.target_skill_id}
        if p.content_ids:
            out["content"] = [{"content_id": c.content_id, "content_type": c.content_type,
                               "disclosure_level": c.disclosure_level}
                              for c in map(ctx.content, p.content_ids) if c is not None]
        if p.edge_ids:
            out["edge_ids"] = list(p.edge_ids)
        if p.problem_id:
            problem = ctx.problem(p.problem_id)
            out["problem"] = ({"problem_id": problem.problem_id, "concept_id": problem.concept_id,
                               "difficulty": problem.difficulty, "template_family_id": problem.template_family_id}
                              if problem else {"problem_id": p.problem_id})
        hypotheses = [r.id for r in p.evidence if r.kind == EvidenceKind.HYPOTHESIS]
        if hypotheses:
            out["hypothesis_ids"] = hypotheses
        if s is not None:
            status = {h.hypothesis_id: h.status for h in s.hypotheses}
            known = [status[h] for h in hypotheses if h in status]
            if known:
                out["hypothesis_status"] = known[0] if len(set(known)) == 1 else known
            if p.action in RAISE_ACTIONS:
                current = s.support.hint_level
                out["support_change"] = ("raise" if p.hint_level > current
                                         else "same" if p.hint_level == current else "lower")
        return out


def _key(p: DecisionProposal) -> str:
    return p.model_dump_json(exclude={"reason"})


def _build(**fields) -> DecisionProposal | None:
    try:
        return DecisionProposal(reason=CANDIDATE_REASON, **fields)
    except (ValidationError, ValueError):
        return None


def _content(ctx: TurnContext, action, intent, skill_id, level):
    types = CONTENT_TYPES.get((action, intent)) or CONTENT_TYPES.get((action, None)) or ()
    for group in types:
        item = _pick_content(ctx, skill_id, group, level)
        if item is not None:
            return item
    return None


def candidate_proposals(s: StudentState, ctx: TurnContext) -> list[DecisionProposal]:
    """Mọi nước đi đáng xét ở lượt này, chưa lọc bằng gate."""
    a = s.latest_assessment
    assessment_ref = [EvidenceRef(kind=EvidenceKind.ASSESSMENT, id=str(a.assessment_id))] if a else []
    message_ref = [EvidenceRef(kind=EvidenceKind.STUDENT_MESSAGE, id=str(s.turn_id))]
    evidence = assessment_ref or message_ref
    target = s.current.target_skill_id
    error_skill = (a.primary_skill_id if a is not None and a.primary_skill_id else None) or target
    support_skills = list(dict.fromkeys([error_skill, target]))
    hypotheses = [h for h in s.hypotheses if h.status in ACTIVE_HYPOTHESIS]
    out: list[DecisionProposal | None] = []

    # Hỏi lại / nhắc lại đề.
    out.append(_build(action=A.CLARIFY, intent=I.RESOLVE_INPUT, evidence=evidence))
    out.append(_build(action=A.CLARIFY, intent=I.RESTATE_TASK, evidence=message_ref))

    # Chẩn đoán.
    for skill_id in support_skills:
        out.append(_build(action=A.DIAGNOSE, intent=I.ELICIT_REASONING, target_skill_id=skill_id, evidence=evidence))
    for h in hypotheses:
        ref = EvidenceRef(kind=EvidenceKind.HYPOTHESIS, id=h.hypothesis_id)
        out.append(_build(action=A.DIAGNOSE, intent=I.DISTINGUISH_HYPOTHESIS, target_skill_id=h.skill_id,
                          evidence=evidence + [ref]))
    for candidate in probe_candidates(s, prerequisite_chains(s, ctx), is_stuck(s)):
        out.append(_build(action=A.DIAGNOSE, intent=I.PROBE_PREREQUISITE, target_skill_id=candidate["skill_id"],
                          evidence=evidence, edge_ids=candidate["edge_ids"]))

    # Hỗ trợ trên bài đang làm.
    for level in sorted(ACTION_SPECS[A.MINIMAL_HINT].hint_levels):
        for intent in sorted(ACTION_SPECS[A.MINIMAL_HINT].intents):
            for skill_id in support_skills:
                item = _content(ctx, A.MINIMAL_HINT, intent, skill_id, level)
                out.append(_build(action=A.MINIMAL_HINT, intent=intent, target_skill_id=skill_id, hint_level=level,
                                  evidence=evidence, content_ids=[item.content_id] if item else []))
    for level in sorted(ACTION_SPECS[A.CONCEPTUAL_QUESTION].hint_levels):
        for h in hypotheses:
            ref = EvidenceRef(kind=EvidenceKind.HYPOTHESIS, id=h.hypothesis_id)
            item = _content(ctx, A.CONCEPTUAL_QUESTION, I.TARGET_MISCONCEPTION, h.skill_id, level)
            out.append(_build(action=A.CONCEPTUAL_QUESTION, intent=I.TARGET_MISCONCEPTION, target_skill_id=h.skill_id,
                              hint_level=level, evidence=evidence + [ref], content_ids=[item.content_id] if item else []))
    for level in sorted(ACTION_SPECS[A.SCAFFOLD].hint_levels):
        for intent in sorted(ACTION_SPECS[A.SCAFFOLD].intents):
            for skill_id in support_skills:
                item = _content(ctx, A.SCAFFOLD, intent, skill_id, level)
                if item is not None:
                    out.append(_build(action=A.SCAFFOLD, intent=intent, target_skill_id=skill_id, hint_level=level,
                                      evidence=evidence, content_ids=[item.content_id]))

    # Ôn kiến thức nền: mỗi cạnh tầng 1, mỗi skill nguồn, một bài của concept nền.
    for edge in ctx.edges:
        if edge.depth != 1 or edge.target_concept_id != s.current.concept_id:
            continue
        for skill_id in edge.source_skill_ids:
            problem = _pick_problem(ctx, s, skill_id, concept_id=edge.source_concept_id)
            for level in sorted(ACTION_SPECS[A.BACKTRACK].hint_levels):
                if problem is not None:
                    out.append(_build(action=A.BACKTRACK, intent=I.REVIEW_PREREQUISITE, target_skill_id=skill_id,
                                      hint_level=level, evidence=evidence, edge_ids=[edge.edge_id],
                                      problem_id=problem.problem_id))

    # Bài mới.
    def problem_move(action, intent, problem: ProblemRef | None, skill_id=None, edge_ids=()):
        if problem is not None:
            out.append(_build(action=action, intent=intent, target_skill_id=skill_id or problem.target_skill_id,
                              evidence=evidence, problem_id=problem.problem_id, edge_ids=list(edge_ids)))

    problem_move(A.CHECK_TRANSFER, I.INDEPENDENT_CHECK, _pick_problem(ctx, s, target, other_family=True))
    problem_move(A.NEXT_PROBLEM, I.CONTINUE_PRACTICE,
                 _pick_problem(ctx, s, target, other_family=True) or _pick_problem(ctx, s, target))
    problem_move(A.NEXT_PROBLEM, I.SWITCH_PROBLEM, _pick_problem(ctx, s, target))
    known = ctx.problem(s.current.problem_id)
    difficulty = s.current.difficulty if s.current.difficulty is not None else (known.difficulty if known else None)
    if difficulty is not None:
        problem_move(A.NEXT_PROBLEM, I.ADVANCE_DIFFICULTY, _pick_problem(ctx, s, target, harder_than=difficulty))
    for following in ctx.next_concepts:
        if not next_concept_open(s, following.other_prerequisite_skill_ids):
            continue
        problem = next((p for p in sorted(ctx.problems, key=lambda p: (p.difficulty, p.problem_id))
                        if p.concept_id == following.concept_id and p.problem_id not in s.attempted_problem_ids), None)
        problem_move(A.NEXT_PROBLEM, I.ADVANCE_CONCEPT, problem, edge_ids=[following.edge_id])
    if s.return_stack:
        frame = s.return_stack[-1]
        out.append(_build(action=A.NEXT_PROBLEM, intent=I.RETURN_TO_PARENT, target_skill_id=frame.skill_id,
                          evidence=evidence, problem_id=frame.problem_id))

    # Kết thúc phiên (trừ system_fallback, dành cho hệ thống).
    for intent in sorted(ACTION_SPECS[A.END_SESSION].intents - {I.SYSTEM_FALLBACK}):
        out.append(_build(action=A.END_SESSION, intent=intent))
    return [p for p in out if p is not None]


def legal_moves(s: StudentState, ctx: TurnContext) -> list[Move]:
    """Các nước đi qua gate ở lượt này, theo thứ tự ưu tiên của plan §9, không trùng nhau."""
    accepted: dict[str, DecisionProposal] = {}
    rule = rule_policy(s, ctx)
    for p in [rule, *candidate_proposals(s, ctx)]:
        if p.action == A.END_SESSION and p.intent == I.SYSTEM_FALLBACK:
            continue
        key = _key(p)
        if key not in accepted and policy_gate(s, p, ctx).status == "accepted":
            accepted[key] = p.model_copy(update={"reason": CANDIDATE_REASON})
    ordered = sorted(accepted.values(), key=lambda p: (ACTION_PRIORITY[p.action], p.action.value, p.intent.value,
                                                        p.hint_level, p.target_skill_id or "", p.problem_id or ""))
    moves, seen = [], {}
    for p in ordered:
        base = f"{p.action.value}.{p.intent.value}.L{p.hint_level}"
        seen[base] = seen.get(base, 0) + 1
        moves.append(Move(move_id=base if seen[base] == 1 else f"{base}.{seen[base]}", proposal=p))
    return moves


def find_move(moves: list[Move], proposal: DecisionProposal) -> Move | None:
    key = _key(proposal)
    return next((m for m in moves if _key(m.proposal) == key), None)
