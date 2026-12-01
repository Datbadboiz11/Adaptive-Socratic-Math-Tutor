"""Check draft isolation and the synthetic full-release path."""
from copy import deepcopy
import json
import os
from pathlib import Path
import sys
from uuid import uuid4

from fastapi.testclient import TestClient
from psycopg import sql
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))

from app import member2_runtime, team_curriculum, team_completion
from app.agent import approved_content
from app.db import connect
from app.embeddings import LocalEmbedder
from app.kb_projection import load_profile, project
from app.kb_sync import sync_projection
from app.main import app
from app.manage import migrate, seed
from app.math_validator import validate
from app.session_contracts import TopicView


@pytest.fixture
def intake(tmp_path, monkeypatch):
    monkeypatch.setattr(team_completion, "APPROVAL_PATH", tmp_path / "completion-approval.json")
    original = team_curriculum.INTAKE
    (tmp_path / "intake.json").write_bytes((original / "intake.json").read_bytes())
    reviews = json.loads((original / "reviews.template.json").read_bytes())
    monkeypatch.setattr(team_curriculum, "INTAKE", tmp_path)
    caches = (team_curriculum.intake_packs, team_curriculum.team_source, member2_runtime.expansion_catalog,
              member2_runtime.runtime_catalog, member2_runtime.demo_topic_ids, member2_runtime.expansion_topics,
              approved_content.load_approved_content)
    for cache in caches:
        cache.cache_clear()
    yield reviews
    for cache in caches:
        cache.cache_clear()


def synthetic_reviews(intake):
    reviews = deepcopy(intake)
    for cid, entry in reviews.items():
        review = entry["review"]
        review.update(review_id="SYNTHETIC-" + cid, reviewer="Synthetic test reviewer",
                      reviewed_at="2026-01-01T00:00:00Z", decision="approved",
                      checklist=dict.fromkeys(review["checklist"], "pass"))
    return reviews


def set_reviews(reviews):
    (team_curriculum.INTAKE / "reviews.json").write_text(json.dumps(reviews), encoding="utf-8")


def team_projection():
    registry, bank, origin, examples = team_curriculum.team_source()
    return project(registry, bank, load_profile(), origin=origin, examples=examples)


def test_intake_keeps_draft_packs_out_of_learner_content(intake):
    assert len(team_curriculum.intake_packs()) == len(member2_runtime.expansion_topics()) == 27
    assert len(member2_runtime.runtime_catalog()) == 78
    assert len(team_projection().chunks) == 91


def test_stale_review_cannot_publish_examples(intake):
    reviews = synthetic_reviews(intake)
    reviews["A06"]["material_sha256"] = "0" * 64
    set_reviews(reviews)
    with pytest.raises(ValueError, match="does not match the pack and worked examples"):
        team_curriculum.team_source()


def test_partial_release_keeps_unreviewed_topics_locked(intake):
    set_reviews({"A06": synthetic_reviews(intake)["A06"]})
    projection = team_projection()
    assert len(projection.chunks) == 98
    assert "TOPIC-A06" in member2_runtime.demo_topic_ids()
    assert "TOPIC-E10" not in member2_runtime.demo_topic_ids()
    assert sum(concept.pilot for concept in projection.registry.concepts) == 14


def test_expansion_exercises_and_errors_use_the_online_validator(intake):
    set_reviews(synthetic_reviews(intake))
    catalog = member2_runtime.runtime_catalog()
    assert len(catalog) == 240
    assert all(catalog[key] == item for key, item in member2_runtime.demo_catalog().items())
    _, bank, _, _ = team_curriculum.team_source()
    for pack in bank.packs:
        if pack.concept_id not in intake:
            continue
        kinds = sorted({case.task.kind for case in pack.problems})
        TopicView(topic_id=f"TOPIC-{pack.concept_id}", title=pack.concept_id, problem_count=6,
                  tutoring_ready=True, internal_demo_available=True, validator_available=True,
                  validator_task_kinds=kinds, reason="Synthetic validation")
        for case in pack.problems:
            item = catalog[(case.case_id, pack.content_version)]
            assert "reference_answer" not in item.public and "reference_steps" not in item.public
            assert validate(item.private, [case.reference_answer])["assessment"]["assessment_status"] == "verified_correct", case.case_id
        for error in pack.errors:
            item = catalog[(error.problem_id, pack.content_version)]
            assert validate(item.private, error.response_steps)["assessment"]["assessment_status"] == "verified_incorrect", error.error_id
    projection = team_projection()
    assert len(projection.chunks) == 280 and not projection.blocked
    assert {chunk.content_version for chunk in projection.chunks} == {projection.registry.content_version}
    content = approved_content.load_approved_content()
    assert len(content.problems) == 240 and len(content.chunks) == 280


@pytest.mark.skipif(not os.getenv("RUN_DB_TESTS") or not os.getenv("KB_MODEL_DIR"),
                    reason="Needs PostgreSQL/pgvector and pinned local embedding weights")
def test_bootstrap_and_sync_with_drafts_then_synthetic_reviews(intake, monkeypatch):
    schema = "test_team_" + uuid4().hex
    with connect() as connection:
        connection.execute(sql.SQL("CREATE SCHEMA {}").format(sql.Identifier(schema)))
    monkeypatch.setenv("PGOPTIONS", "-c search_path=" + schema)
    monkeypatch.setenv("DEMO_MODE", "true")
    monkeypatch.setenv("TUTOR_ENABLED", "true")
    monkeypatch.setenv("TUTOR_RAG_MODE", "full")
    monkeypatch.setenv("TUTOR_AGENT", "off")
    monkeypatch.setenv("LLM_ENABLED", "false")
    monkeypatch.setenv("VALIDATOR_TIMEOUT_SECONDS", "3")
    try:
        _exercise_release(intake)
    finally:
        with connect() as connection:
            connection.execute(sql.SQL("DROP SCHEMA {} CASCADE").format(sql.Identifier(schema)))


def _exercise_release(intake):
    with connect() as connection:
        migrate(connection)
        seed(connection)
        member2_runtime.seed_member2(connection)
        assert member2_runtime.seed_team_expansion(connection)["pending_review"] == 27
        student = connection.execute("SELECT student_id FROM profiles ORDER BY student_id LIMIT 1").fetchone()["student_id"]
    embedder = LocalEmbedder(load_profile(), Path(os.environ["KB_MODEL_DIR"]))
    base = sync_projection(team_projection(), embedder, activate=True)
    with TestClient(app) as client:
        login = client.post("/api/v1/demo/login", json={"demo_profile_id": student})
        headers = {"Authorization": "Bearer " + login.json()["access_token"]}
        body = {"request_id": str(uuid4()), "demo_profile_id": student, "topic_id": "TOPIC-A06"}
        draft_topics = client.get("/api/v1/topics", headers=headers).json()
        assert len(draft_topics) == 41
        waiting = next(topic for topic in draft_topics if topic["topic_id"] == "TOPIC-A06")
        assert waiting["problem_count"] == 0 and not waiting["internal_demo_available"]
        assert client.post("/api/v1/sessions", headers=headers, json=body).status_code == 409
        previous = client.post("/api/v1/sessions", headers=headers,
                               json={**body, "request_id": str(uuid4()), "topic_id": "TOPIC-N02"})
        assert previous.status_code == 201, previous.text

        set_reviews(synthetic_reviews(intake))
        for cache in (team_curriculum.team_source, member2_runtime.expansion_catalog, member2_runtime.runtime_catalog,
                      member2_runtime.demo_topic_ids):
            cache.cache_clear()
        with connect() as connection:
            assert member2_runtime.seed_team_expansion(connection)["inserted"] == 162
            assert member2_runtime.seed_team_expansion(connection)["inserted"] == 0
        expanded = sync_projection(team_projection(), embedder, activate=True)
        assert expanded["chunks"] == 280 and expanded["snapshot_id"] != base["snapshot_id"]
        assert sync_projection(team_projection(), embedder, activate=True)["computed_embeddings"] == 0
        topics = client.get("/api/v1/topics", headers=headers).json()
        assert sum(topic["tutoring_ready"] for topic in topics) == 40
        sessions = [("N02", previous.json(), "0.4.0-member2-review")]
        for concept_id in ("A06", "E10", "N02"):
            body.update(request_id=str(uuid4()), topic_id=f"TOPIC-{concept_id}")
            session = client.post("/api/v1/sessions", headers=headers, json=body)
            assert session.status_code == 201, session.text
            sessions.append((concept_id, session.json(), expanded["registry_version"]))
        for concept_id, current, expected_version in sessions:
            response = client.post(f"/api/v1/sessions/{current['session_id']}/turns", headers=headers, json={
                "request_id": str(uuid4()), "expected_state_version": current["state_version"],
                "opportunity_id": current["current_opportunity_id"], "action": "request_hint", "steps": [],
            })
            assert response.status_code == 200, response.text
            ref = response.json()["tutor"]["content_refs"][0]
            assert (ref["content_id"], ref["content_version"]) == (f"{concept_id}-hint-1", expected_version)
