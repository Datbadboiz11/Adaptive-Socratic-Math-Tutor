"""Agent của Member 3 trong luồng web: thay bước chọn chiến lược (``tutor.choose_policy``) cho bài đã duyệt.

Web vẫn giữ những gì nó đang làm đúng: chấm bài (``validate``), luật ghi bằng chứng và BKT trên DB
(``eligibility``, ``tutor_service.persist_evidence``), lấy nội dung đã duyệt kèm biên nhận
(``teaching_runtime``), idempotency và transaction. Agent chỉ quyết định **làm gì tiếp theo** (action,
intent, mức gợi ý, bài nên giao) và viết câu cho các action không có nội dung đã duyệt (hỏi lại, làm rõ,
xác nhận, đề nghị tạm dừng); gợi ý và ví dụ vẫn ưu tiên đoạn KB đã duyệt của Member 2.

State của Agent (``StudentState``: mức hỗ trợ, giả thuyết lỗi, lượt gần đây, bài đã làm) nằm trong
checkpoint riêng của phiên, thread ``str(session_id)``, cùng bảng ``tutor_checkpoints`` với web (web dùng
thread ``session_id:request_id`` nên không trùng). Mỗi lượt, state được đồng bộ với web trước khi chạy:
bài hiện tại theo opportunity của web, mastery của skill đích theo ``knowledge_states``. Kết luận ghi
bằng chứng lấy đúng kết luận web sẽ lưu (``observe_submission(verdict=...)``), nên mastery hai bên khớp.

Chế độ (``TUTOR_AGENT``, quyết định của lead 28/11/2026):

- ``llm`` (mặc định): LLM Agent (``LLMProposer``) qua gate, câu viết bằng LLM có verifier chống lộ đáp
  án. Chỉ gọi model khi ``LLM_ENABLED=true`` và có key (``LLMSettings.from_env``) và phiên còn lượt gọi;
  nếu không thì dùng Rule-policy của Agent và ghi lý do.
- ``rule``: Rule-policy + gate của Agent, không gọi model.
- ``off``: không dùng Agent, giữ policy cũ của web.

Agent lỗi ở bất kỳ bước nào thì web dùng policy cũ (``tutor.choose_policy``) và ghi ``agent.error``.

Giới hạn của bản đầu, ghi rõ để không hiểu nhầm là đã có:

- Phiên web gắn một chủ đề (concept) và chưa có return stack, nên context của Agent chỉ còn bài cùng
  concept chưa làm trong phiên; cạnh prerequisite và concept kế tiếp của KG bị bỏ khỏi context. Agent
  chưa backtrack hay chuyển concept trên web.
- ``next_problem``/``check_transfer`` không tự đổi bài: web trả lời xác nhận và ghi bài Agent chọn
  (``recommended_problem_id``); khi học sinh bấm "Bài tiếp", web giao bài đó nếu còn khả dụng.
- Chỉ áp cho lượt nộp bài và xin gợi ý trên bài đã duyệt trong danh mục; giải thích/ví dụ theo yêu
  cầu và bài mẫu cũ vẫn đi đường cũ.
"""
from __future__ import annotations

from collections.abc import Callable
from functools import lru_cache
import os
from uuid import UUID, uuid4

from app.agent.approved_content import ApprovedTools, approved_services, load_approved_content
from app.agent.decide import RulePolicyProposer
from app.agent.decision import (
    ACTION_SPECS, MAX_HINT_LEVEL, DecisionIntent as I, ExperimentConfiguration, PedagogicalAction as A, SkillState,
    StudentState, SupportState,
)
from app.agent.graph import TurnInput, TutorEngine, task_for
from app.agent.kg_tool import KGTool
from app.agent.llm_proposer import LLMProposer, decision_config
from app.agent.observation import observe_submission
from app.agent.validator_analyzer import ValidatorAnalyzer
from app.generation.llm_generator import LLMResponseGenerator
from app.llm.client import LLMDisabled, LLMSettings, OpenAIResponsesClient

VERSION = "web-agent-0.2.0"
MODES = ("llm", "rule", "off")
TRIGGERS = frozenset({"submit", "request_hint"})
# Action của Agent → action của API web.
WEB_ACTION = {
    A.CLARIFY: "clarify", A.DIAGNOSE: "ask", A.MINIMAL_HINT: "hint", A.CONCEPTUAL_QUESTION: "hint",
    A.SCAFFOLD: "hint", A.BACKTRACK: "hint", A.CHECK_TRANSFER: "confirm", A.NEXT_PROBLEM: "confirm",
    A.END_SESSION: "offer_pause",
}
NEXT_BUTTON = "“Thử bài tiếp”"
# Lời mời sang bài Agent đã chọn, theo intent của next_problem ("transfer": check_transfer).
MOVE_ON = {
    "transfer": f"Em làm đúng rồi! Bấm {NEXT_BUTTON} để tự làm một bài khác dạng, lần này không có gợi ý nhé.",
    I.SWITCH_PROBLEM: f"Bài này đang khó, mình thử một bài khác rồi quay lại sau nhé. Bấm {NEXT_BUTTON} để sang bài mới.",
    I.ADVANCE_DIFFICULTY: f"Em làm tốt lắm! Bấm {NEXT_BUTTON} để thử một bài khó hơn.",
    None: f"Em làm đúng rồi! Bấm {NEXT_BUTTON} để luyện thêm một bài nữa.",
}
# Nguồn câu của Agent → ``response_source`` mà API web chấp nhận.
WEB_SOURCE = {"llm": "openai", "template": "draft_template", "template_fallback": "draft_template",
              "system": "assessment_feedback"}

# Thay được trong test: checkpointer cho state của Agent và client LLM.
checkpointer_factory: Callable[[], object] | None = None
client_factory: Callable[[LLMSettings], object] = OpenAIResponsesClient


def mode(env=os.environ) -> str:
    value = env.get("TUTOR_AGENT", "llm").strip().lower()
    if value not in MODES:
        raise ValueError(f"TUTOR_AGENT must be one of {MODES}")
    return value


@lru_cache(maxsize=1)
def content():
    return load_approved_content()


@lru_cache(maxsize=1)
def knowledge_graph() -> KGTool:
    return KGTool()  # chỉ cạnh đã duyệt (registry.v3: 68 cạnh duyệt ngày 30/11/2026)


def applies(state: dict) -> bool:
    """Lượt này do Agent quyết định: nộp bài hoặc xin gợi ý, trên bài đã duyệt, web có đủ context."""
    if mode() == "off" or state.get("action") not in TRIGGERS or state.get("agent_context") is None:
        return False
    problem = state["problem"]
    approved = content().problems.get(problem.get("problem_id"))
    return approved is not None and problem.get("content_version", approved.ref.problem_version) == approved.ref.problem_version


def _checkpointer():
    if checkpointer_factory is not None:
        return checkpointer_factory()
    from app.checkpoints import PostgresCheckpoints

    return PostgresCheckpoints()


class WebTools:
    """Tools thật của Agent (KG, RAG đã duyệt, problem bank), thu về phạm vi phiên web: bài cùng concept,
    còn khả dụng trong phiên; không cạnh prerequisite và concept kế tiếp (web chưa có return stack và
    phiên gắn một chủ đề)."""

    def __init__(self, inner: ApprovedTools, available: set[str]):
        self.inner, self.available = inner, available

    def __call__(self, state: StudentState, config):
        ctx = self.inner(state, config)
        problems = [p for p in ctx.problems if p.concept_id == state.current.concept_id
                    and (p.problem_id in self.available or p.problem_id == state.current.problem_id)]
        return ctx.model_copy(update={"problems": problems, "edges": [], "next_concepts": []})


def _models(state: dict):
    """Proposer, generator và lý do khi không dùng LLM."""
    if mode() == "rule":
        return RulePolicyProposer(), None, "rule_mode"
    if not state.get("llm_allowed", True):
        return RulePolicyProposer(), None, "session_call_limit"
    try:
        settings = LLMSettings.from_env()
    except LLMDisabled:
        return RulePolicyProposer(), None, "llm_unconfigured"
    client = client_factory(settings)
    return LLMProposer(client), LLMResponseGenerator(client), None


def _relation(web_relation: str | None) -> str:
    return web_relation if web_relation in {"initial", "near_practice", "cross_family", "repeat"} else "initial"


def sync(engine: TutorEngine, ctx: dict, problem_id: str) -> None:
    """Đưa state của Agent về đúng phiên web trước lượt: mở state nếu chưa có, bỏ lượt dở của request
    khác, đặt bài hiện tại theo opportunity của web và mastery của skill đích theo DB."""
    sid = UUID(ctx["session_id"])
    cfg = engine._cfg(sid)
    snapshot = engine.graph.get_state(cfg)
    if not snapshot.values:
        engine.start(ctx["student_id"], problem_id, session_id=sid)
        snapshot = engine.graph.get_state(cfg)
    elif snapshot.next and snapshot.values["turn_input"]["request_id"] != ctx["request_id"]:
        # Lượt trước của Agent dở dang nhưng web đã xử lý xong lượt đó theo đường khác: bỏ phần dở.
        engine.graph.update_state(cfg, {"student": snapshot.values["student"]}, as_node="commit")
        snapshot = engine.graph.get_state(cfg)
    if snapshot.next:
        return  # cùng request gửi lại: TutorEngine chạy tiếp từ node lỗi
    s = StudentState.model_validate(snapshot.values["student"])
    update: dict = {"status": "active"}  # vòng đời phiên do web quản lý
    opportunity = UUID(ctx["opportunity_id"])
    delivered_level = int(ctx.get("assistance_level") or 0)
    if s.current.opportunity_id != opportunity:
        if s.current.problem_id == problem_id:
            update["current"] = s.current.model_copy(update={"opportunity_id": opportunity})
        else:
            ref = content().problem_ref(problem_id)
            update.update(current=task_for(ref, opportunity, _relation(ctx.get("relation"))),
                          latest_assessment=None, latest_submission=[], observation=None, probes=[])
            if s.current.problem_id not in s.attempted_problem_ids:
                update["attempted_problem_ids"] = s.attempted_problem_ids + [s.current.problem_id]
            if ref.concept_id not in s.visited_concept_ids:
                update["visited_concept_ids"] = s.visited_concept_ids + [ref.concept_id]
        update["support"] = SupportState(hint_level=delivered_level)
    elif s.support.hint_level != delivered_level:
        # The web commit records what was delivered. Agent checkpoints can be ahead of it.
        update["support"] = s.support.model_copy(update={"hint_level": delivered_level})
    if mastery := ctx.get("mastery"):
        skills = {k.skill_id: k for k in s.skills}
        known = skills.get(mastery["skill_id"]) or SkillState(skill_id=mastery["skill_id"], p_mastery=mastery["mastery"],
                                                               independent_observations=0,
                                                               parameter_version=mastery.get("parameter_version"))
        skills[known.skill_id] = known.model_copy(update={
            "p_mastery": mastery["mastery"], "independent_observations": mastery["evidence_count"],
            "parameter_version": mastery.get("parameter_version") or known.parameter_version})
        update["skills"] = list(skills.values())
    s = s.model_copy(update=update)
    engine.graph.update_state(cfg, {"student": s.model_dump(mode="json")}, as_node="commit")


def run(state: dict, fallback: dict) -> dict:
    """Quyết định của Agent cho một lượt web, ở dạng ``policy`` của web. ``fallback`` là kết quả của
    ``tutor.choose_policy`` trên cùng lượt: giữ các bộ đếm tiến độ của web và là đường lui khi Agent lỗi."""
    ctx, problem = state["agent_context"], state["problem"]
    proposer, generator, llm_skipped = _models(state)
    verdict = state.get("eligibility_preview")
    validation = state["validation"]
    raw_id = validation.get("assessment", {}).get("assessment_id")
    available = ctx.get("available_problem_ids", [])
    if validation["assessment"]["assessment_status"] == "verified_correct":
        available = ctx.get("transfer_problem_ids", available)
    # Agent đọc đúng kết quả web vừa chấm (không chấm lại), cùng assessment_id với lượt web lưu.
    analyzer = ValidatorAnalyzer(content().validator_task, validate=lambda task, lines: validation,
                                 new_id=(lambda: UUID(raw_id)) if raw_id else uuid4)
    services = approved_services(
        content(), analyzer=analyzer,
        observer=lambda s, a, ledger: observe_submission(s, ledger, verdict=verdict)[0],
        tools=WebTools(ApprovedTools(content(), knowledge_graph()), set(available)),
        proposer=proposer, response_generator=generator)
    engine = TutorEngine(decision_config(ExperimentConfiguration.FULL, proposer), services, _checkpointer())
    sync(engine, ctx, problem["problem_id"])
    sid = UUID(ctx["session_id"])
    turn = TurnInput(request_id=UUID(ctx["request_id"]), trigger=state["action"],
                     steps=list(state.get("steps") or []) if state["action"] == "submit" else [])
    reply = engine.turn(sid, turn)
    decision = engine.decisions(sid)[-1]
    final = decision.final
    return to_web_policy(final, reply, decision, fallback, state, llm_skipped, engine.config)


def to_web_policy(final, reply, decision, fallback: dict, state: dict, llm_skipped, config) -> dict:
    action = WEB_ACTION[final.action]
    current_level = int(state["opportunity"]["assistance_level"])
    message, source = reply.message, WEB_SOURCE.get(str(reply.response_source), "draft_template")
    if final.action == A.SCAFFOLD:
        if final.hint_level == MAX_HINT_LEVEL:
            if current_level == MAX_HINT_LEVEL:
                action, source = "offer_pause", "assessment_feedback"
                message = "Em đã xem giải thích và ví dụ khác. Em có thể tự thử lại, chuyển bài hoặc tạm dừng."
            else:
                action = "explanation"
        elif final.intent == I.ANALOGOUS_EXAMPLE:
            action = "different_example"
    assistance = ACTION_SPECS[final.action].counts_as_assistance
    level = final.hint_level if assistance else current_level
    recommended = final.problem_id if final.action in {A.NEXT_PROBLEM, A.CHECK_TRANSFER} else None
    if recommended:
        # Câu của Agent chép đề bài mới, nhưng web chỉ đổi bài khi học sinh bấm nút: nếu giữ, em có thể
        # gõ đáp án bài mới vào ô của bài cũ. Nói đúng việc em cần làm, không nêu đề hay đáp án.
        key = "transfer" if final.action == A.CHECK_TRANSFER else final.intent
        message, source = MOVE_ON.get(key, MOVE_ON[None]), "draft_template"
    return {**fallback, "action": action, "message": message, "hint_level": max(level, current_level),
            "gives_help": assistance and level > current_level, "candidates": [message],
            "agent": {"version": VERSION, "mode": mode(), "decision_id": str(decision.decision_id),
                      "action": final.action.value, "intent": final.intent.value, "hint_level": final.hint_level,
                      "target_skill_id": final.target_skill_id, "problem_id": final.problem_id,
                      "recommended_problem_id": recommended, "decision_source": decision.final_source.value,
                      "fallback_reason": decision.fallback_reason, "llm_skipped": llm_skipped,
                      "response_source": source, "agent_message": reply.message,
                      "policy_version": config.policy_version, "prompt_version": config.prompt_version,
                      "model_id": config.model_id}}


def decide(state: dict, fallback: dict) -> dict:
    """Điểm vào từ ``tutor``: Agent nếu áp dụng được, không thì (hoặc khi lỗi) policy cũ của web."""
    if not applies(state):
        return fallback
    try:
        return run(state, fallback)
    except Exception as error:  # noqa: BLE001 — lượt học sinh không được hỏng vì Agent
        return {**fallback, "agent": {"version": VERSION, "mode": mode(), "error": type(error).__name__}}
