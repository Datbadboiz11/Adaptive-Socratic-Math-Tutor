"""Agent của Member 3 trong graph web (``app.agent_runtime`` gọi từ node ``policy`` của ``app.tutor``).

Chạy graph web thật trên bài đã duyệt, không DB (RAG ``no_rag``, checkpoint trong bộ nhớ) và không gọi
API (LLM giả). Đường có DB nằm ở ``tests/test_member2_runtime.py``."""
from pathlib import Path
import sys
from uuid import uuid4

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
sys.path.insert(0, str(ROOT))
from langgraph.checkpoint.memory import InMemorySaver  # noqa: E402

from app import agent_runtime, knowledge, tutor  # noqa: E402
from app.agent.decision import StudentState  # noqa: E402
from app.agent.rule_policy import POLICY_VERSION as RULE_POLICY_VERSION, rule_policy  # noqa: E402
from app.generation.llm_generator import LLMResponseGenerator  # noqa: E402
from app.generation.templates import TemplateGenerator  # noqa: E402
from app.agent.llm_proposer import LLMProposer, proposal_to_output  # noqa: E402
from app.llm.fakes import FakeLLMClient  # noqa: E402
from app.member2_runtime import runtime_catalog  # noqa: E402
from app.agent.approved_content import reference_answers  # noqa: E402

CATALOG = {pid: item for (pid, _), item in runtime_catalog().items()}
P1, P2, P3 = (f"D-N02-M2-ORIG02-P-0{n}" for n in (1, 2, 3))
WEB_ACTIONS = {"ask", "hint", "explanation", "different_example", "confirm", "clarify", "offer_pause"}


def test_web_agent_catalog_covers_all_approved_member_batches():
    content = agent_runtime.content()

    assert len(content.problems) == 240
    assert len({problem.ref.concept_id for problem in content.problems.values()}) == 40
    assert len(content.chunks) == 280
    assert "D-N01-M1-ORIG02-P-01" in content.problems
    assert "D-F10-M3-ORIG01-P-06" in content.problems


class WebSession:
    """Một phiên web giả lập đúng phần state mà ``tutor_service.process`` dựng cho graph."""

    def __init__(self, problem=P1, mastery=None, others=()):
        self.session_id, self.student = str(uuid4()), "WEB-AGENT-" + uuid4().hex[:8]
        self.masteries = {m["skill_id"]: m for m in [*others, *([mastery] if mastery else [])]}
        self.graph = tutor.build_graph(InMemorySaver())
        self.go(problem)

    @property
    def mastery(self):
        return self.masteries.get(CATALOG[self.problem].public["primary_skill_id"])

    def go(self, problem, relation="initial", opportunity=None):
        self.problem, self.opportunity, self.relation = problem, opportunity or str(uuid4()), relation
        self.level, self.received, self.first, self.no_progress, self.best = 0, False, True, 0, 0
        self.used = getattr(self, "used", set()) | {problem}

    def turn(self, action, steps=()):
        item = CATALOG[self.problem]
        request = str(uuid4())
        state = {
            "problem": item.private,
            "opportunity": {"target_skill_id": item.public["primary_skill_id"], "assistance_level": self.level,
                            "assistance_received": self.received, "is_first_attempt": self.first,
                            "relation": self.relation, "no_progress_count": self.no_progress,
                            "best_progress": self.best},
            "observed": False, "near": False, "action": action, "steps": list(steps), "llm_allowed": True,
            "teaching": {"mode": "no_rag"},
            "agent_context": {
                "session_id": self.session_id, "student_id": self.student, "request_id": request,
                "opportunity_id": self.opportunity, "relation": self.relation, "assistance_level": self.level,
                "session_problem_ids": sorted(self.used), "masteries": list(self.masteries.values())}}
        out = self.graph.invoke(state, {"configurable": {"thread_id": f"{self.session_id}:{request}"}})
        response = out["response"]
        assert response["action"] in WEB_ACTIONS and 0 <= response["hint_level"] <= 4
        self.received = self.received or response["counts_as_assistance"]
        self.level, self.no_progress, self.best = response["hint_level"], out["policy"]["no_progress_count"], \
            out["policy"]["best_progress"]
        assessment = out["validation"]["assessment"]
        if out["eligibility_preview"]["eligible"] and self.mastery:  # như persist_evidence ghi DB
            after = knowledge.update(self.mastery["mastery"], assessment["assessment_status"] == "verified_correct")
            self.masteries[self.mastery["skill_id"]] = {**self.mastery, "mastery": after["mastery_after"],
                                                       "evidence_count": self.mastery["evidence_count"] + 1}
        if assessment["assessment_status"] in {"verified_correct", "verified_incorrect"}:
            self.first = False
        return out

    def agent_values(self) -> dict:
        saver = agent_runtime.checkpointer_factory()
        return saver.get_tuple({"configurable": {"thread_id": self.session_id, "checkpoint_ns": ""}}).checkpoint["channel_values"]

    def agent_state(self) -> StudentState:
        return StudentState.model_validate(self.agent_values()["student"])

    def last_decision_opportunity(self) -> str:
        decision = self.agent_values()["decision_log"][-1]
        return str(decision["opportunity_id"] if isinstance(decision, dict) else decision.opportunity_id)


@pytest.fixture
def agent(monkeypatch):
    saver = InMemorySaver()
    monkeypatch.setattr(agent_runtime, "checkpointer_factory", lambda: saver)
    monkeypatch.setenv("TUTOR_AGENT", "rule")
    monkeypatch.setenv("LLM_ENABLED", "false")
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    return saver


def test_the_agent_chooses_the_web_turn_on_approved_problems(agent):
    web = WebSession()
    out = web.turn("submit", ["-52"])
    assert out["validation"]["assessment"]["assessment_status"] == "verified_incorrect"
    record = out["policy"]["agent"]
    assert tutor.agent_decided(out) and record["decision_source"] == "rule_policy"
    assert record["policy_version"] == RULE_POLICY_VERSION and record["llm_skipped"] == "rule_mode"
    assert out["response"]["policy_version"] == RULE_POLICY_VERSION
    assert out["response"]["decision_id"] == record["decision_id"]
    assert out["response"]["response_source"] in {"draft_template", "assessment_feedback"}
    assert out["response"]["message"] == out["policy"]["message"] and "52" not in out["response"]["message"]
    # Agent đọc đúng kết quả web vừa chấm, không chấm lại.
    state = web.agent_state()
    assert str(state.latest_assessment.assessment_id) == out["validation"]["assessment"]["assessment_id"]
    assert str(state.current.opportunity_id) == web.opportunity


def test_agent_state_carries_over_turns_and_hints_climb_one_level_at_a_time(agent):
    web = WebSession()
    levels = []
    for _ in range(4):
        levels.append(web.turn("request_hint")["response"]["hint_level"])
    assert levels == sorted(levels) and all(b - a <= 1 for a, b in zip([0, *levels], levels))
    assert max(levels) >= 2
    state = web.agent_state()
    assert [t.actor for t in state.recent_turns].count("student") == 4
    assert state.support.hint_level >= levels[-1]


def test_level_four_with_no_rag_does_not_record_undelivered_support(agent):
    web = WebSession()
    for level in (1, 2, 3):
        assert web.turn("request_hint")["response"]["hint_level"] == level

    result = web.turn("request_hint")
    assert result["policy"]["agent"]["hint_level"] == 4
    assert result["response"]["hint_level"] == 3
    assert not result["response"]["counts_as_assistance"]
    assert not result["response"]["content_refs"]
    assert result["response"]["message"] != result["policy"]["message"]


def test_first_independent_attempt_updates_mastery_like_the_web(agent):
    web = WebSession(mastery={"skill_id": CATALOG[P1].public["primary_skill_id"], "mastery": 0.5,
                              "evidence_count": 2, "parameter_version": knowledge.VERSION})
    out = web.turn("submit", ["52"])
    assert out["eligibility_preview"] == {"eligible": True, "reason": "first_independent_verified"}
    skill = web.agent_state().skill(CATALOG[P1].public["primary_skill_id"])
    assert skill.independent_observations == 3
    assert skill.p_mastery == pytest.approx(knowledge.update(0.5, True)["mastery_after"])
    again = web.turn("submit", ["52"])
    assert again["eligibility_preview"]["eligible"] is False
    assert web.agent_state().skill(skill.skill_id).independent_observations == 3


def test_a_new_web_problem_resets_the_agent_task_and_a_recommendation_stays_in_the_session(agent):
    web = WebSession()
    out = web.turn("submit", ["52"])
    recommended = out["response"].get("recommended_problem_id")
    if out["policy"]["agent"]["action"] in {"next_problem", "check_transfer"}:
        assert out["response"]["action"] == "confirm"
        assert recommended in CATALOG and recommended not in web.used
    else:
        assert recommended is None
    web.go(recommended or P2, relation="cross_family")
    web.turn("submit", ["0"])
    state = web.agent_state()
    assert state.current.problem_id == web.problem and str(state.current.opportunity_id) == web.opportunity
    assert P1 in state.attempted_problem_ids and state.status == "active"


def test_the_agent_sees_the_kg_and_only_problems_not_yet_given_in_the_session(agent, monkeypatch):
    seen = {}
    original = agent_runtime.ApprovedTools.__call__

    def spy(self, state, config):
        ctx = original(self, state, config)
        seen["problems"] = [p.problem_id for p in ctx.problems]
        seen["edges"], seen["next"] = ctx.edges, ctx.next_concepts
        return ctx

    monkeypatch.setattr(agent_runtime.ApprovedTools, "__call__", spy)
    web = WebSession()
    web.used |= {P2}
    web.turn("submit", ["52"])
    assert P1 in seen["problems"] and P2 not in seen["problems"]
    concepts = {pid.split("-")[1] for pid in seen["problems"]}
    # Mỗi concept nền và concept kế tiếp đều có bài, kể cả N09 xếp cuối danh sách KG.
    assert {"N02", "N01"} | {n.concept_id for n in seen["next"]} <= concepts
    assert any(e.source_concept_id == "N01" for e in seen["edges"])


class EchoAgent(LLMProposer):
    """LLM giả trả đúng đề xuất của Rule-policy: đi hết đường Agent (prompt, schema, parse, gate)."""

    def __call__(self, state, ctx):
        self.client.push(proposal_to_output(rule_policy(state, ctx)))
        return super().__call__(state, ctx)


class EchoWriter(LLMResponseGenerator):
    templates = TemplateGenerator()

    def __call__(self, inp, feedback):
        self.client.push({"message": self.templates(inp), "content_ids_used": [c.content_id for c in inp.content]})
        return super().__call__(inp, feedback)


def test_llm_mode_is_the_default_and_goes_through_the_llm_agent(agent, monkeypatch):
    monkeypatch.delenv("TUTOR_AGENT", raising=False)
    monkeypatch.setenv("LLM_ENABLED", "true")
    monkeypatch.setenv("OPENAI_API_KEY", "fake-key-for-tests")
    monkeypatch.delenv("OPENAI_MODEL", raising=False)
    monkeypatch.delenv("AGENT_MODEL", raising=False)
    client, models = FakeLLMClient(), []
    monkeypatch.setattr(agent_runtime, "client_factory", lambda settings: models.append(settings.model) or client)
    monkeypatch.setattr(agent_runtime, "LLMProposer", EchoAgent)
    monkeypatch.setattr(agent_runtime, "LLMResponseGenerator", EchoWriter)
    assert agent_runtime.mode() == "llm"
    out = WebSession().turn("submit", ["-52"])
    record = out["policy"]["agent"]
    assert record["decision_source"] == "agent" and record["llm_skipped"] is None
    assert record["model_id"] == client.model and client.requests
    assert models == ["gpt-5-mini", "gpt-4o-mini"]
    assert out["response"]["response_source"] in {"openai", "draft_template"}


def test_llm_mode_without_a_configured_model_uses_the_agent_rule_policy(agent, monkeypatch):
    monkeypatch.setenv("TUTOR_AGENT", "llm")
    monkeypatch.setattr(agent_runtime, "client_factory", lambda settings: pytest.fail("must not build a client"))
    out = WebSession().turn("submit", ["-52"])
    assert out["policy"]["agent"]["llm_skipped"] == "llm_unconfigured"
    assert out["policy"]["agent"]["decision_source"] == "rule_policy"


def test_off_mode_and_agent_failures_keep_the_old_web_policy(agent, monkeypatch):
    monkeypatch.setenv("TUTOR_AGENT", "off")
    old = WebSession().turn("request_hint")
    assert "agent" not in old["policy"] and old["response"]["policy_version"] == tutor.MEMBER2_POLICY_VERSION
    monkeypatch.setenv("TUTOR_AGENT", "rule")

    def broken(state, fallback):
        raise RuntimeError("agent down")

    monkeypatch.setattr(agent_runtime, "run", broken)
    failed = WebSession().turn("request_hint")
    assert failed["policy"]["agent"] == {"version": agent_runtime.VERSION, "mode": "rule", "error": "RuntimeError"}
    assert not tutor.agent_decided(failed)
    assert failed["response"]["message"] == old["response"]["message"]
    assert failed["response"]["policy_version"] == tutor.MEMBER2_POLICY_VERSION


def test_only_approved_problems_and_supported_actions_reach_the_agent(agent):
    state = {"action": "request_explanation", "problem": {"problem_id": P1}, "agent_context": {}}
    assert not agent_runtime.applies(state)
    assert not agent_runtime.applies({**state, "action": "submit", "problem": {"problem_id": "LIN-006"}})
    assert not agent_runtime.applies({**state, "action": "submit", "agent_context": None})
    assert agent_runtime.applies({**state, "action": "submit"})
    assert not agent_runtime.applies({**state, "action": "submit",
                                      "problem": {"problem_id": P1, "content_version": "retired"}})
    with pytest.raises(ValueError):
        agent_runtime.mode({"TUTOR_AGENT": "maybe"})


def test_moving_on_asks_for_the_next_button_instead_of_quoting_the_new_problem(agent):
    """Web chỉ đổi bài khi học sinh bấm nút: câu trả lời không được chép đề bài mới vào bài đang làm."""
    web = WebSession()
    out = web.turn("submit", ["52"])
    if out["response"]["action"] != "confirm":
        pytest.skip("Rule-policy did not move on here")
    recommended = out["response"]["recommended_problem_id"]
    prompt = CATALOG[recommended].public["prompt"]
    assert "Thử bài tiếp" in out["response"]["message"] and prompt not in out["response"]["message"]
    assert out["policy"]["agent"]["agent_message"]  # câu gốc của Agent vẫn được ghi để phân tích


# ---------------------------------------------------------------- KG trên web: ôn nền, quay lại, chuyển concept

LOW_N01 = {"skill_id": "SK-N01-SIGNED-ADD", "mastery": 0.15, "evidence_count": 3, "parameter_version": knowledge.VERSION}


def stuck_until_backtrack(web):
    out = web.turn("submit", ["7"])
    for _ in range(6):
        if out["policy"]["agent"]["action"] == "backtrack":
            return out
        out = web.turn("request_hint")
    pytest.fail("the agent never reviewed the prerequisite")


def test_backtrack_reviews_the_prerequisite_and_returns_to_the_parent_problem(agent):
    web = WebSession(others=[LOW_N01])
    out = stuck_until_backtrack(web)
    review = out["response"]["recommended_problem_id"]
    assert review.startswith("D-N01-") and out["response"]["move"] == "review_prerequisite"
    assert "Thử bài tiếp" in out["response"]["message"] and CATALOG[review].public["prompt"] not in out["response"]["message"]
    parent = web.opportunity
    web.go(review, relation="cross_family")
    back = web.turn("submit", reference_answers(review))
    assert back["policy"]["agent"]["intent"] == "return_to_parent"
    assert (back["response"]["move"], back["response"]["recommended_problem_id"]) == ("return_to_parent", P1)
    assert back["response"]["return_opportunity_id"] == parent
    state = web.agent_state()
    assert state.return_stack == [] and str(state.current.opportunity_id) == parent
    web.go(P1, relation="repeat", opportunity=parent)
    again = web.turn("submit", ["52"])
    assert again["validation"]["assessment"]["assessment_status"] == "verified_correct"
    assert web.last_decision_opportunity() == parent


def test_staying_on_the_parent_problem_drops_the_pending_review(agent):
    web = WebSession(others=[LOW_N01])
    stuck_until_backtrack(web)
    assert len(web.agent_state().return_stack) == 1
    out = web.turn("submit", ["52"])  # không bấm "Thử bài tiếp", làm tiếp bài gốc
    assert web.last_decision_opportunity() == web.opportunity
    assert out["policy"]["agent"]["intent"] != "return_to_parent" and web.agent_state().return_stack == []


def solve_two_problems(web):
    """Hai lần đúng độc lập liên tiếp (điều kiện sẵn sàng): bài hiện tại, rồi bài Agent giao."""
    first = web.turn("submit", reference_answers(web.problem))
    web.go(first["response"]["recommended_problem_id"], relation="cross_family")
    return web.turn("submit", reference_answers(web.problem))


def test_a_ready_student_moves_to_the_next_concept_on_the_kg(agent):
    skill = CATALOG[P1].public["primary_skill_id"]
    good = {"mastery": 0.95, "evidence_count": 5, "parameter_version": knowledge.VERSION}
    web = WebSession(mastery={"skill_id": skill, **good}, others=[{**LOW_N01, **good}])
    out = solve_two_problems(web)
    assert out["policy"]["agent"]["intent"] == "advance_concept"
    following = out["response"]["recommended_problem_id"]
    assert not following.startswith("D-N02-") and out["response"]["move"] == "advance_concept"
    assert "chủ đề tiếp theo" in out["response"]["message"]


def test_the_next_concept_waits_while_its_other_prerequisites_are_unproven(agent):
    skill = CATALOG[P1].public["primary_skill_id"]
    web = WebSession(mastery={"skill_id": skill, "mastery": 0.95, "evidence_count": 5,
                              "parameter_version": knowledge.VERSION})
    out = solve_two_problems(web)
    assert out["policy"]["agent"]["intent"] in {"advance_concept", "advance_difficulty"}
    if out["policy"]["agent"]["intent"] == "advance_concept":
        # Chỉ concept kế tiếp không cần kỹ năng nền nào khác mới được mở (G32).
        following = out["response"]["recommended_problem_id"].split("-")[1]
        assert next(n for n in agent_runtime.knowledge_graph()("N02").next_concepts
                    if n.concept_id == following).other_prerequisite_skill_ids == []
