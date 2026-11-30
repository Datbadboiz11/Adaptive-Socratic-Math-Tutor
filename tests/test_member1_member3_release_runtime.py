"""Member 1/3 approved releases, final-answer checks and shared runtime catalog."""
from pathlib import Path
import sys

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
sys.path.insert(0, str(ROOT / "scripts/authoring"))

from app.assessment_modes import TASK_KINDS  # noqa: E402
from app.authoring_math import expected, response_value  # noqa: E402
from app.curriculum import PilotBank  # noqa: E402
from app.final_answer import is_final_form  # noqa: E402
from app.math_validator import validate  # noqa: E402
from app.member2_runtime import (  # noqa: E402
    all_demo_catalog, approved_demo_problem, demo_catalog, demo_catalog_member1,
    demo_catalog_member3, demo_topic_ids,
)
from build_member1_release import _prepare as prepare_member1_release, _seed_preflight  # noqa: E402
from build_member3_release import _prepare as prepare_member3_release  # noqa: E402

M1_RELEASE = ROOT / "content/authoring/batches/member1-original.v1"
M3_RELEASE = ROOT / "content/authoring/batches/member3-original.v1"
M1_REVIEW = ROOT / "artifacts/member1-review-02"
M3_REVIEW = ROOT / "artifacts/member3-review-01"
MEMBER1_RUNTIME_KINDS = {
    "square_root", "rational_simplify", "rational_equation", "linear_substitution",
    "linear_function_sign", "quadratic_sign",
}


def test_all_member1_references_are_checked_and_runtime_gradeable():
    bank = PilotBank.model_validate_json((M1_RELEASE / "approved-bank.json").read_bytes())
    catalog = demo_catalog_member1()
    seen_kinds = set()
    for pack in bank.packs:
        for case in [*pack.problems, *pack.examples]:
            task = case.task
            assert expected(task) == response_value(task, case.reference_answer), case.case_id
            assert is_final_form(task.kind, task.expression, case.reference_answer,
                                 getattr(case, "prompt", "")), case.case_id
        for problem in pack.problems:
            if problem.task.kind in MEMBER1_RUNTIME_KINDS:
                seen_kinds.add(problem.task.kind)
                private = catalog[(problem.case_id, pack.content_version)].private
                result = validate(private, [problem.reference_answer])["assessment"]
                assert result["assessment_status"] == "verified_correct", (problem.case_id, result)
    assert seen_kinds == MEMBER1_RUNTIME_KINDS
    assert MEMBER1_RUNTIME_KINDS <= TASK_KINDS


def test_member1_final_form_rules_reject_unfinished_or_malformed_shapes():
    invalid = [
        ("square_root", "sqrt(324)", "sqrt(324)"),
        ("rational_simplify", "x*x-25|x+5", "x*x-25|x+5;{-5}"),
        ("rational_equation", "x+5|x-2;2|1", "x=2; S={9}"),
        ("linear_substitution", "2*x+3*y=13;4*x-y=5", "x;1;2,3"),
        ("linear_function_sign", "x-6", "x=6;positive:x>5;negative:x<6"),
        ("quadratic_sign", "sign;x*x+4*x+8", "roots={}; signs=+,-"),
    ]
    for kind, expression, response in invalid:
        assert not is_final_form(kind, expression, response), (kind, response)


def test_release_builders_validate_approvals_and_full_seed_preflight():
    m1_registry, m1_bank, m1_reviews, m1_basis = prepare_member1_release(M1_REVIEW)
    m1_projection = _seed_preflight(m1_registry, m1_bank)
    assert m1_basis == "user_confirmed_approval"
    assert len(m1_reviews) == len(m1_bank.packs) == 13
    assert len(m1_projection) == 78
    assert {row[2] for row in m1_projection} == {f"TOPIC-{pack.concept_id}" for pack in m1_bank.packs}

    _, m3_bank, m3_reviews, m3_projection = prepare_member3_release(M3_REVIEW)
    assert len(m3_reviews) == len(m3_bank.packs) == 14
    assert len(m3_projection) == 84
    ids = {item["review"]["review_id"] for item in m3_reviews.values()}
    assert len(ids) == 14


def test_shared_runtime_catalog_has_40_topics_and_240_approved_problems():
    from app.sessions import topic_validator_tasks

    catalog = all_demo_catalog()
    assert (len(demo_catalog()), len(demo_catalog_member1()), len(demo_catalog_member3())) == (78, 78, 84)
    assert len(catalog) == 240
    assert len(demo_topic_ids()) == 40
    rows_by_topic = {}
    for item in catalog.values():
        row = {
            "problem_id": item.public["problem_id"],
            "content_version": item.public["content_version"],
            "topic_id": item.topic_id,
            "review_status": "human_approved",
            "primary_skill_id": item.public["primary_skill_id"],
            "content_hash": item.content_hash,
            "public_payload": item.public,
        }
        assert approved_demo_problem(row) == item
        rows_by_topic.setdefault(item.topic_id, []).append(row)
    assert set(rows_by_topic) == set(demo_topic_ids())
    for topic_id, rows in rows_by_topic.items():
        assert len(rows) == 6
        assert topic_validator_tasks(topic_id, rows, True)
        assert topic_validator_tasks(topic_id, rows, False) == []


def test_topics_endpoint_marks_all_40_approved_topics_ready(monkeypatch):
    from app import sessions

    rows = []
    for item in all_demo_catalog().values():
        rows.append({
            "topic_id": item.topic_id,
            "title": item.title,
            "problem_id": item.public["problem_id"],
            "content_version": item.public["content_version"],
            "primary_skill_id": item.public["primary_skill_id"],
            "public_payload": item.public,
            "review_status": "human_approved",
            "content_hash": item.content_hash,
        })
    rows.sort(key=lambda row: (row["topic_id"], row["problem_id"]))

    class Result:
        def fetchall(self):
            return rows

    class Connection:
        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def execute(self, *_args, **_kwargs):
            return Result()

    monkeypatch.setattr(sessions, "connect", Connection)
    monkeypatch.setattr(sessions, "tutor_enabled", lambda: True)
    topics = sessions.topics(student=None)

    assert len(topics) == 40
    assert {topic.topic_id for topic in topics} == demo_topic_ids()
    assert all(topic.problem_count == 6 for topic in topics)
    assert all(topic.tutoring_ready and topic.internal_demo_available for topic in topics)


def test_member3_runtime_projection_keeps_proposal_contract_narrow():
    from pydantic import ValidationError
    from app.member2_problem_contract import PublicTask
    from app.runtime_demo_contract import RuntimeDemoTask

    with pytest.raises(ValidationError):
        PublicTask(kind="vieta", expression="sum_product; x*x-9*x+14")
    assert RuntimeDemoTask(kind="vieta", expression="sum_product; x*x-9*x+14").kind == "vieta"
