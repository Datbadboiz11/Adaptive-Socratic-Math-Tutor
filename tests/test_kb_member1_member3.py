"""Combined reviewed KB sources and safe direct/metadata fallback behavior."""
from pathlib import Path
import sys

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
sys.path.insert(0, str(ROOT / "scripts/kb"))

from app.embeddings import DeterministicBootstrapEmbedder  # noqa: E402
from app.kb_projection import (  # noqa: E402
    load_approved_batches, load_example_publications, load_profile, load_source, project, project_all,
)
from app.member2_runtime import all_demo_catalog, demo_catalog  # noqa: E402
from app import teaching_runtime, tutor  # noqa: E402


def _state(item, action, *, mode="full", reason="snapshot_unavailable"):
    policy_action = {
        "request_hint": "hint",
        "request_explanation": "explanation",
        "request_example": "different_example",
        "submit": "hint",
    }[action]
    message = item.private["hint_ladder"][0] if policy_action == "hint" else "generic policy message"
    policy = {"action": policy_action, "message": message, "hint_level": 1 if policy_action == "hint" else 0}
    problem = dict(item.private)
    if mode == "full":
        problem["_approved_teaching"] = item.approved_teaching
    public = item.public
    return {
        "problem": problem,
        "action": action,
        "policy": policy,
        "retrieval": {"mode": mode, "fallback_reason": reason, "delivered_refs": []},
        "teaching_context": [],
        "selected_chunk": None,
        "teaching": {
            "mode": mode,
            "snapshot_id": None,
            "concept_id": public["concept_id"],
            "content_version": public["content_version"],
            "family_id": public["family_id"],
            "source_group": item.source_group,
            "problem_id": public["problem_id"],
        },
        "opportunity": {"assistance_level": 0},
    }


def _full_submit_state(item, steps, *, assistance_level=0, reason=None):
    from app.math_validator import validate

    validation = validate(item.private, steps)
    state = {
        "problem": dict(item.private),
        "action": "submit",
        "steps": steps,
        "validation": validation,
        "opportunity": {
            "assistance_level": assistance_level,
            "no_progress_count": 0,
            "best_progress": 0,
            "relation": "initial",
        },
        "observed": False,
        "near": False,
        "teaching": {
            "mode": "full",
            "concept_id": item.public["concept_id"],
            "content_version": item.public["content_version"],
            "problem_id": item.public["problem_id"],
        },
        "retrieval": {"fallback_reason": reason, "delivered_refs": []},
        "teaching_context": [],
        "selected_chunk": None,
    }
    state["policy"] = tutor.choose_policy(state)
    return state


def test_three_reviewed_sources_project_one_complete_40_concept_snapshot():
    batches = load_approved_batches()
    examples = load_example_publications("all")
    profile = DeterministicBootstrapEmbedder(load_profile()).profile
    projection = project_all(batches, profile, examples=examples)
    assert [(item.owner, len(item.bank.packs)) for item in batches] == [
        ("Member 1", 13), ("Member 2", 13), ("Member 3", 14),
    ]
    assert len(examples) == len({item.case_id for item in examples}) == 120
    assert len(projection.registry.concepts) == 40
    assert len(projection.chunks) == 280 and not projection.blocked
    assert sum(chunk.kind == "example" for chunk in projection.chunks) == 120
    assert {chunk.provenance.registry_hash for chunk in projection.chunks} == set(projection.source_registry_hashes)
    m2_registry, m2_bank, m2_origin = load_source("member2-v2")
    m2_projection = project(m2_registry, m2_bank, profile, origin=m2_origin,
                            examples=load_example_publications("member2-v2"))
    combined_chunks = {(chunk.content_id, chunk.content_version): chunk for chunk in projection.chunks}
    assert all(combined_chunks[(chunk.content_id, chunk.content_version)].content_hash == chunk.content_hash
               for chunk in m2_projection.chunks)


def test_member2_source_and_approved_private_payload_remain_unchanged():
    examples = load_example_publications("member2-v2")
    catalog = demo_catalog()
    assert len(examples) == 39 and len(catalog) == 78
    for item in catalog.values():
        assert set(item.private) == set(item.public) | {"assessment_mode", "hint_ladder", "review"}


def test_bootstrap_hash_embedder_is_deterministic_and_explicitly_nonsemantic():
    embedder = DeterministicBootstrapEmbedder(load_profile())
    first = embedder.embed_many(["reviewed teaching text", "another text"])
    second = embedder.embed_many(["reviewed teaching text", "another text"])
    assert first == second
    assert first[0] != first[1]
    assert all(len(vector) == embedder.profile.dimension for vector in first)
    assert embedder.profile.provider == "deterministic_bootstrap"
    assert embedder.profile.profile_id != load_profile().profile_id


def test_docker_bootstrap_selects_deterministic_profile_without_weights(monkeypatch):
    from app import kb_bootstrap

    captured = {}

    def sync(projection, embedder, *, activate):
        captured.update(projection=projection, embedder=embedder, activate=activate)
        return {"snapshot_id": projection.snapshot_id, "activated": activate}

    monkeypatch.setattr(kb_bootstrap, "sync_projection", sync)
    result = kb_bootstrap.sync_runtime_snapshot(
        model_dir=ROOT / "content/kb/embedding-profile.v1.json" / "not-a-model-dir")
    assert captured["activate"] is True
    assert captured["embedder"].profile.provider == "deterministic_bootstrap"
    assert len(captured["projection"].registry.concepts) == 40
    assert len(captured["projection"].chunks) == 280
    assert result["embedding_strategy"] == "deterministic_bootstrap"


@pytest.mark.parametrize("action", ["request_hint", "request_explanation", "request_example"])
def test_full_mode_serves_reviewed_content_fallback_for_all_40_topics(action):
    from app.member2_runtime import demo_topic_ids

    by_topic = {}
    for item in all_demo_catalog().values():
        by_topic.setdefault(item.topic_id, item)
    assert set(by_topic) == set(demo_topic_ids()) and len(by_topic) == 40
    for topic_id, item in by_topic.items():
        state = _state(item, action)
        candidate = tutor.member2_fallback(state)
        if action == "request_hint":
            assert candidate["message"] == item.private["hint_ladder"][0], topic_id
            assert candidate["response_source"] == "reviewed_hint"
        elif action == "request_explanation":
            assert candidate["message"] == item.approved_teaching["explanation"], topic_id
            assert candidate["response_source"] == "reviewed_pack"
        else:
            approved_texts = {entry["text"] for entry in item.approved_teaching["examples"]}
            assert candidate["message"] in approved_texts, topic_id
            assert candidate["response_source"] == "reviewed_pack"
        prepared = tutor.guard({**state, "candidate": candidate})
        assert prepared["response"]["counts_as_assistance"]
        assert prepared["response"]["content_review_status"] == "human_approved"
        assert prepared["response"]["content_refs"] == []
        assert prepared["pack_fallback"] == {
            "concept_id": item.approved_teaching["concept_id"],
            "pack_version": item.approved_teaching["pack_version"],
        }


def test_level_four_without_kb_content_falls_back_to_the_approved_pack_for_all_40_topics():
    by_topic = {}
    for item in all_demo_catalog().values():
        by_topic.setdefault(item.topic_id, item)
    for topic_id, item in by_topic.items():
        state = _state(item, "request_hint")
        state["policy"] = {"action": "explanation", "message": "agent message", "hint_level": 4,
                           "agent": {"hint_level": 4, "response_source": "draft_template"}}
        candidate = tutor.model_wording(state)
        assert candidate["response_source"] == "reviewed_pack", topic_id
        assert candidate["message"].startswith(item.approved_teaching["explanation"]), topic_id
        assert "Chưa có phần giải thích" not in candidate["message"]
        prepared = tutor.guard({**state, "candidate": candidate})
        assert prepared["response"]["message"] == candidate["message"], topic_id
        assert prepared["response"]["counts_as_assistance"]
        assert prepared["pack_fallback"]["concept_id"] == item.approved_teaching["concept_id"]


def test_full_mode_correct_n01_submission_keeps_confirmation_and_is_not_assistance():
    item = next(item for item in all_demo_catalog().values()
                if item.public["concept_id"] == "N01"
                and item.private["task"]["expression"] == "-18+11")
    state = _full_submit_state(item, ["-7"])
    assert state["policy"]["action"] == "confirm"

    candidate = tutor.member2_fallback(state)
    prepared = tutor.guard({**state, "candidate": candidate})
    response = prepared["response"]
    assert response["message"] == "Em đã tìm được nghiệm đúng. Em có muốn thử bài tiếp theo không?"
    assert response["counts_as_assistance"] is False
    assert response["content_refs"] == []


@pytest.mark.parametrize(
    "concept_id,steps,assistance_level,policy_action",
    [
        ("E02", ["7*x=35"], 0, "ask"),
        ("N01", ["not an answer"], 0, "clarify"),
        ("N01", ["0"], 3, "offer_pause"),
    ],
)
def test_full_mode_submit_preserves_non_support_policy_messages(
    concept_id, steps, assistance_level, policy_action,
):
    item = next(item for item in all_demo_catalog().values()
                if item.public["concept_id"] == concept_id)
    state = _full_submit_state(item, steps, assistance_level=assistance_level)
    assert state["policy"]["action"] == policy_action

    candidate = tutor.member2_fallback(state)
    prepared = tutor.guard({**state, "candidate": candidate})
    response = prepared["response"]
    assert candidate["message"] == state["policy"]["message"]
    assert response["message"] == state["policy"]["message"]
    assert response["counts_as_assistance"] is False
    assert response["content_refs"] == []


def test_full_mode_submit_hint_uses_safe_pack_fallback_only_for_missing_snapshot_or_content():
    item = next(item for item in all_demo_catalog().values()
                if item.public["concept_id"] == "N01")
    for reason in ("snapshot_unavailable", "no_eligible_content"):
        state = _state(item, "submit", reason=reason)
        candidate = tutor.member2_fallback(state)
        prepared = tutor.guard({**state, "candidate": candidate})
        assert candidate["response_source"] == "reviewed_hint"
        assert candidate["message"] == state["policy"]["message"]
        assert prepared["response"]["counts_as_assistance"] is True
        assert prepared["response"]["content_refs"] == []
        assert prepared["pack_fallback"] == {
            "concept_id": item.approved_teaching["concept_id"],
            "pack_version": item.approved_teaching["pack_version"],
        }


def test_g2_incorrect_equation_free_task_prefers_its_reviewed_hint_ladder():
    item = next(item for item in all_demo_catalog().values()
                if item.public["concept_id"] == "N01")
    state = _full_submit_state(item, ["0"])
    state["validation"]["assessment"]["error_family"] = None
    state["policy"] = tutor.choose_policy(state)
    assert state["policy"]["action"] == "hint"
    assert state["policy"]["message"] == item.private["hint_ladder"][0]


def test_no_rag_stays_isolated_and_does_not_use_pack_fallback(monkeypatch):
    def forbidden(*args, **kwargs):
        raise AssertionError("No-RAG touched withdrawal or retrieval state")

    monkeypatch.setattr(teaching_runtime, "connect", forbidden)
    monkeypatch.setattr(teaching_runtime, "withdrawn_pack", forbidden)
    retrieved = teaching_runtime.retrieve_context({
        "teaching": {"mode": "no_rag", "snapshot_id": "unavailable"},
        "policy": {"action": "hint"},
    })
    assert retrieved["teaching_context"] == []
    assert retrieved["retrieval"]["retrieved_refs"] == []
    item = next(iter(all_demo_catalog().values()))
    state = _state(item, "request_hint", mode="no_rag", reason=None)
    fallback = tutor.member2_fallback(state)
    assert fallback["message"] == item.private["hint_ladder"][0]
    assert fallback["response_source"] == "reviewed_hint"
    prepared = tutor.guard({**state, "candidate": fallback})
    assert "pack_fallback" not in prepared


def test_withdrawal_and_submit_outage_never_fabricate_private_delivery():
    item = next(iter(all_demo_catalog().values()))
    withdrawn = _state(item, "request_hint", reason="withdrawn_pack_version")
    candidate = tutor.member2_fallback(withdrawn)
    assert candidate["response_source"] == "assessment_feedback"
    assert candidate["message"] not in item.private["hint_ladder"]
    prepared = tutor.guard({**withdrawn, "candidate": candidate})
    assert not prepared.get("pack_fallback")
    assert prepared["response"]["content_refs"] == []

    outage = _state(item, "submit", reason="retrieval_unavailable")
    candidate = tutor.member2_fallback(outage)
    prepared = tutor.guard({**outage, "candidate": candidate})
    assert candidate["response_source"] == "assessment_feedback"
    assert candidate["message"] not in item.private["hint_ladder"]
    assert not prepared["response"]["counts_as_assistance"]
    assert prepared["response"]["hint_level"] == 0
    assert not prepared["response"]["content_refs"]


def test_pack_fallback_delivery_is_serialized_with_withdrawal():
    class Result:
        def fetchone(self):
            return {"1": 1}

    class Connection:
        def __init__(self, withdrawn):
            self.withdrawn = withdrawn

        def execute(self, statement, params=None):
            if "SELECT 1 FROM kb_withdrawals" in statement:
                return Result() if self.withdrawn else EmptyResult()
            return Result()

    class EmptyResult:
        def fetchone(self):
            return None

    prepared = {"pack_fallback": {"concept_id": "A01", "pack_version": "0.4.0-member2-review"},
                "response": {"content_refs": []}}
    assert not teaching_runtime.delivery_still_authorized(Connection(True), prepared)
    assert teaching_runtime.delivery_still_authorized(Connection(False), prepared)
