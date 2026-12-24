"""Progress unit checks and isolated PostgreSQL acceptance tests."""
import json
import os
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import sys
from uuid import uuid4

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app import knowledge, progress  # noqa: E402


def test_parameter_set_loads_skill_rows_and_falls_back_to_bootstrap(monkeypatch):
    source = {
        "parameter_version": "mapped-v1",
        "source": "curated calibration",
        "skills": {
            "SK-A": {"prior": .3, "learn": .12, "guess": .2, "slip": .1, "forget": 0}
        },
    }
    monkeypatch.setattr(Path, "read_text", lambda self, encoding="utf-8": json.dumps(source))

    loaded = knowledge.load_parameter_set(Path("synthetic-parameters.json"))
    assert knowledge.parameters_for("SK-A", loaded)["parameter_version"] == "mapped-v1"
    assert knowledge.parameters_for("SK-OTHER", loaded)["parameter_version"] == knowledge.VERSION
    assert knowledge.parameters_for("SK-OTHER", loaded)["prior"] == knowledge.PARAMETERS["prior"]


def test_parameter_set_rejects_guess_that_overlaps_slip(monkeypatch):
    source = {
        "parameter_version": "invalid-v1",
        "skills": {
            "SK-A": {"prior": .3, "learn": .12, "guess": .9, "slip": .1, "forget": 0}
        },
    }
    monkeypatch.setattr(Path, "read_text", lambda self, encoding="utf-8": json.dumps(source))
    with pytest.raises(ValueError, match="Guess"):
        knowledge.load_parameter_set(Path("invalid-parameters.json"))


def test_vietnamese_initialization_has_a_valid_row_for_each_registered_concept_skill():
    parameter_path = ROOT / "content" / "bkt.vietnamese_init.v1.json"
    registry_path = ROOT / "content" / "curriculum" / "registry.v2.json"
    parameters = knowledge.load_parameter_set(parameter_path)
    registry = json.loads(registry_path.read_text(encoding="utf-8"))
    skills = {skill["skill_id"] for concept in registry["concepts"] for skill in concept["skills"]}
    assert parameters["parameter_version"] == knowledge.VIETNAMESE_INIT_VERSION
    assert set(parameters["skills"]) == skills
    assert len(parameters["skills"]) == 40
    assert all(knowledge.parameters_for(skill, parameters)["parameter_version"] == knowledge.VIETNAMESE_INIT_VERSION
               for skill in skills)


def test_bkt_update_applies_optional_forgetting_transition():
    params = {"learn": .2, "guess": .2, "slip": .1, "forget": .2}
    result = knowledge.update(.5, True, params)
    prediction = .5 * (1 - params["slip"]) + .5 * params["guess"]
    posterior = .5 * (1 - params["slip"]) / prediction
    expected = posterior * (1 - params["forget"]) + (1 - posterior) * params["learn"]
    assert result["mastery_after"] == pytest.approx(expected)


DB_REQUIRED = pytest.mark.skipif(
    not os.getenv("RUN_DB_TESTS"), reason="PostgreSQL integration requires RUN_DB_TESTS=1"
)


@pytest.fixture(scope="module")
def isolated_database():
    import psycopg
    from psycopg import sql
    from app.db import connect
    from app.manage import migrate, seed

    name = "test_progress_" + uuid4().hex
    original = {key: os.getenv(key) for key in
                ("PGOPTIONS", "DEMO_MODE", "TUTOR_ENABLED", "LLM_ENABLED")}
    with connect() as connection:
        connection.execute(sql.SQL("CREATE SCHEMA {}").format(sql.Identifier(name)))
    os.environ.update(PGOPTIONS=f"-c search_path={name}", DEMO_MODE="true",
                      TUTOR_ENABLED="true", LLM_ENABLED="false")
    try:
        with connect() as connection:
            assert migrate(connection)
            seed(connection)
        with connect() as connection:
            assert migrate(connection) == []
            assert seed(connection)["bkt_parameter_rows_inserted"] == 0
            assert connection.execute(
                "SELECT count(*) AS n FROM bkt_parameter_versions"
            ).fetchone()["n"] == 41
        yield
    finally:
        for key, value in original.items():
            if value is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = value
        with connect() as connection:
            connection.execute(sql.SQL("DROP SCHEMA {} CASCADE").format(sql.Identifier(name)))


def _profile(connection, label="progress test"):
    student_id = "PROGRESS-" + uuid4().hex
    connection.execute(
        "INSERT INTO profiles(student_id,display_name) VALUES (%s,%s)",
        (student_id, label),
    )
    return student_id


def _one_opportunity(connection, student_id):
    problem = connection.execute(
        "SELECT problem_id,content_version,primary_skill_id,topic_id FROM problems ORDER BY problem_id LIMIT 1"
    ).fetchone()
    session_id, opportunity_id = uuid4(), uuid4()
    connection.execute(
        "INSERT INTO sessions(session_id,student_id,topic_id,current_opportunity_id) VALUES (%s,%s,%s,%s)",
        (session_id, student_id, problem["topic_id"], opportunity_id),
    )
    connection.execute(
        """INSERT INTO opportunities
           (opportunity_id,session_id,student_id,problem_id,content_version,target_skill_id,relation,ordinal)
           VALUES (%s,%s,%s,%s,%s,%s,'initial',1)""",
        (opportunity_id, session_id, student_id, problem["problem_id"],
         problem["content_version"], problem["primary_skill_id"]),
    )
    turn_id, request_id = uuid4(), uuid4()
    connection.execute(
        """INSERT INTO turns(turn_id,session_id,opportunity_id,request_id,action,steps,assessment,response,pipeline)
           VALUES (%s,%s,%s,%s,'submit','[]'::jsonb,'{}'::jsonb,'{}'::jsonb,'{}'::jsonb)""",
        (turn_id, session_id, opportunity_id, request_id),
    )
    return problem["primary_skill_id"], opportunity_id, turn_id, problem["problem_id"]


@DB_REQUIRED
@pytest.mark.usefixtures("isolated_database")
def test_sync_progress_is_idempotent_and_assistance_does_not_change_mastery():
    from app.db import connect

    with connect() as connection:
        student_id = _profile(connection)
        skill_id, opportunity_id, turn_id, problem_id = _one_opportunity(connection, student_id)
        observation_id = uuid4()
        params = progress.parameters_for(connection, skill_id)
        values = knowledge.update(params["prior"], True, params)
        connection.execute(
            """INSERT INTO observations(observation_id,student_id,opportunity_id,skill_id,turn_id,correct,
               prediction_before,mastery_before,mastery_after,parameter_version,protocol_version)
               VALUES (%s,%s,%s,%s,%s,true,%s,%s,%s,%s,'test-v1')""",
            (observation_id, student_id, opportunity_id, skill_id, turn_id,
             values["prediction_before"], values["mastery_before"], values["mastery_after"],
             params["parameter_version"]),
        )
        from psycopg.types.json import Jsonb
        connection.execute(
            "INSERT INTO mastery_history(observation_id,state_before,state_after) VALUES (%s,%s,%s)",
            (observation_id, Jsonb({"mastery": values["mastery_before"], "evidence_count": 0}),
             Jsonb({"mastery": values["mastery_after"], "evidence_count": 1})),
        )
        first = progress.sync_knowledge_progress(
            connection, student_id, skill_id, correct=True, params=params,
            observation_id=observation_id, mastery_before=values["mastery_before"],
            mastery_after=values["mastery_after"],
        )
        retry = progress.sync_knowledge_progress(
            connection, student_id, skill_id, correct=True, params=params,
            observation_id=observation_id,
        )
        assert first["evidence_count"] == retry["evidence_count"] == 1
        mastery, recent = retry["mastery_after"], retry["recent_independent"]
        assisted = progress.sync_knowledge_progress(
            connection, student_id, skill_id, correct=True, assisted=True,
        )
        assert assisted["mastery_after"] == mastery
        assert assisted["recent_independent"] == recent == [True]
        assert assisted["evidence_count"] == 1
        assert assisted["assisted_correct"] == 1
        connection.execute(
            "UPDATE opportunities SET outcome='independent_correct' WHERE opportunity_id=%s",
            (opportunity_id,),
        )
        _, repeated_opportunity, _, _ = _one_opportunity(connection, student_id)
        connection.execute(
            "UPDATE opportunities SET relation='repeat',outcome='independent_correct' WHERE opportunity_id=%s",
            (repeated_opportunity,),
        )
        summary = progress.student_progress_summary(connection, student_id)
        assert summary["independent_correct"] == 2
        assert summary["independent_observations"] == 1
        assert summary["independent_correct_observations"] == 1
        second_problem = connection.execute(
            "SELECT problem_id,content_version,primary_skill_id,topic_id FROM problems WHERE problem_id<>%s LIMIT 1",
            (problem_id,),
        ).fetchone()
        opened_session, opened_opportunity = uuid4(), uuid4()
        connection.execute(
            "INSERT INTO sessions(session_id,student_id,topic_id,current_opportunity_id) VALUES (%s,%s,%s,%s)",
            (opened_session, student_id, second_problem["topic_id"], opened_opportunity),
        )
        connection.execute(
            """INSERT INTO opportunities
               (opportunity_id,session_id,student_id,problem_id,content_version,target_skill_id,relation,ordinal)
               VALUES (%s,%s,%s,%s,%s,%s,'initial',1)""",
            (opened_opportunity, opened_session, student_id, second_problem["problem_id"],
             second_problem["content_version"], second_problem["primary_skill_id"]),
        )
        summary = progress.student_progress_summary(connection, student_id)
        assert summary["problems_attempted"] == 1


@DB_REQUIRED
@pytest.mark.usefixtures("isolated_database")
def test_progress_load_is_cross_session_and_profile_scoped():
    from app.db import connect

    with connect() as connection:
        student_id = _profile(connection, "owner")
        other_student = _profile(connection, "other owner")
        _, _, _, problem_id = _one_opportunity(connection, student_id)
        skill_id = "SK-PROGRESS-TEST"
        progress.sync_knowledge_progress(connection, student_id, skill_id, correct=True)
        hypothesis = {
            "hypothesis_id": "hyp-1", "skill_id": skill_id,
            "misconception_id": "M_TEST_01", "status": "suspected",
            "evidence_ids": ["turn:test"],
        }
        progress.sync_hypotheses(connection, student_id, [hypothesis, hypothesis])
        owner_state = progress.load_agent_initial_progress(connection, student_id)
        other_state = progress.load_agent_initial_progress(connection, other_student)
        assert owner_state["skills"][0].independent_observations == 1
        assert owner_state["hypotheses"][0].hypothesis_id == "hyp-1"
        assert owner_state["attempted_problem_ids"] == [problem_id]
        assert other_state == {"skills": [], "hypotheses": [], "attempted_problem_ids": []}
        summary = progress.student_progress_summary(connection, student_id)
        assert summary["session_count"] == 1 and summary["problems_attempted"] == 1
        assert summary["skills"][0]["status"] == "insufficient_data"
        assert summary["hypotheses"][0]["misconception_id"] == "M_TEST_01"


@DB_REQUIRED
@pytest.mark.usefixtures("isolated_database")
def test_replay_recomputes_all_observations_under_one_registered_version():
    from app.db import connect
    from psycopg.types.json import Jsonb

    with connect() as connection:
        student_id = _profile(connection)
        skill_id = None
        evidence = []
        mastery = knowledge.PARAMETERS["prior"]
        for correct in (True, False):
            current_skill, opportunity_id, turn_id, _ = _one_opportunity(connection, student_id)
            skill_id = skill_id or current_skill
            assert current_skill == skill_id
            values = knowledge.update(mastery, correct)
            observation_id = uuid4()
            connection.execute(
                """INSERT INTO observations(observation_id,student_id,opportunity_id,skill_id,turn_id,correct,
                   prediction_before,mastery_before,mastery_after,parameter_version,protocol_version)
                   VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,'test-v1')""",
                (observation_id, student_id, opportunity_id, skill_id, turn_id, correct,
                 values["prediction_before"], values["mastery_before"], values["mastery_after"],
                 knowledge.VERSION),
            )
            connection.execute(
                "INSERT INTO mastery_history(observation_id,state_before,state_after) VALUES (%s,%s,%s)",
                (observation_id,
                 Jsonb({"mastery": values["mastery_before"], "evidence_count": len(evidence),
                        "parameter_version": knowledge.VERSION}),
                 Jsonb({"mastery": values["mastery_after"], "evidence_count": len(evidence) + 1,
                        "parameter_version": knowledge.VERSION})),
            )
            evidence.append((observation_id, correct))
            mastery = values["mastery_after"]
        connection.execute(
            """INSERT INTO bkt_parameter_versions
               (parameter_version,skill_id,prior,learn,guess,slip,forget,source_type,
                source_description,limitations,metadata)
               VALUES ('replay-v2',%s,.35,.18,.15,.12,0,'default_pooled',%s,%s,%s)""",
            (skill_id, "test parameter set", "test only", Jsonb({"origin": "unit test"})),
        )
        ordered = connection.execute(
            """SELECT correct FROM observations WHERE student_id=%s AND skill_id=%s
               ORDER BY created_at,observation_id""",
            (student_id, skill_id),
        ).fetchall()
        result = progress.replay_skill_mastery(connection, student_id, skill_id, "replay-v2")
        expected_params = {
            "parameter_version": "replay-v2", "prior": .35, "learn": .18,
            "guess": .15, "slip": .12, "forget": 0,
        }
        expected_mastery = .35
        for row in ordered:
            expected_mastery = knowledge.update(expected_mastery, row["correct"], expected_params)["mastery_after"]
        assert result["replayed_observations"] == len(ordered) == 2
        assert result["mastery"] == pytest.approx(expected_mastery)
        assert connection.execute(
            "SELECT count(*) AS n FROM observations WHERE student_id=%s AND skill_id=%s AND parameter_version='replay-v2'",
            (student_id, skill_id),
        ).fetchone()["n"] == 2
        state = connection.execute(
            "SELECT mastery,evidence_count,parameter_version FROM knowledge_states WHERE student_id=%s AND skill_id=%s",
            (student_id, skill_id),
        ).fetchone()
        assert state["mastery"] == pytest.approx(expected_mastery)
        assert state["evidence_count"] == 2 and state["parameter_version"] == "replay-v2"


@DB_REQUIRED
@pytest.mark.usefixtures("isolated_database")
def test_parallel_updates_across_sessions_keep_all_evidence():
    from app.db import connect

    with connect() as connection:
        student_id = _profile(connection)
    skill_id = "SK-PARALLEL-TEST"

    def update_one(correct):
        with connect() as connection:
            return progress.sync_knowledge_progress(
                connection, student_id, skill_id, correct=correct,
            )

    results = list(ThreadPoolExecutor(max_workers=6).map(
        update_one, [True, False, True, True, False, True, False, True]
    ))
    with connect() as connection:
        state = connection.execute(
            "SELECT evidence_count FROM knowledge_states WHERE student_id=%s AND skill_id=%s",
            (student_id, skill_id),
        ).fetchone()
        durable = connection.execute(
            "SELECT independent_observations,recent_independent FROM student_skill_progress WHERE student_id=%s AND skill_id=%s",
            (student_id, skill_id),
        ).fetchone()
    assert state["evidence_count"] == 8
    assert durable["independent_observations"] == 8
    assert len(durable["recent_independent"]) == 5
    assert all(result["parameter_version"] == knowledge.VERSION for result in results)


@DB_REQUIRED
@pytest.mark.usefixtures("isolated_database")
def test_parameter_version_failure_rolls_back_without_partial_progress():
    from app.db import connect

    with connect() as connection:
        student_id = _profile(connection)
        skill_id = "SK-ROLLBACK-TEST"
        progress.sync_knowledge_progress(connection, student_id, skill_id, correct=True)
    with pytest.raises(ValueError, match="No BKT parameters"):
        with connect() as connection:
            progress.sync_knowledge_progress(
                connection, student_id, skill_id, correct=True,
                parameter_version="missing-version",
            )
    with connect() as connection:
        row = connection.execute(
            "SELECT evidence_count FROM knowledge_states WHERE student_id=%s AND skill_id=%s",
            (student_id, skill_id),
        ).fetchone()
    assert row["evidence_count"] == 1


@DB_REQUIRED
@pytest.mark.usefixtures("isolated_database")
def test_mid_sync_foreign_key_failure_rolls_back_both_progress_tables():
    import psycopg
    from app.db import connect

    with connect() as connection:
        student_id = _profile(connection)
    skill_id = "SK-MID-ROLLBACK-TEST"
    with pytest.raises(psycopg.errors.ForeignKeyViolation):
        with connect() as connection:
            progress.sync_knowledge_progress(
                connection, student_id, skill_id, correct=True,
                observation_id=uuid4(),
            )
    with connect() as connection:
        state = connection.execute(
            "SELECT 1 FROM knowledge_states WHERE student_id=%s AND skill_id=%s",
            (student_id, skill_id),
        ).fetchone()
        durable = connection.execute(
            "SELECT 1 FROM student_skill_progress WHERE student_id=%s AND skill_id=%s",
            (student_id, skill_id),
        ).fetchone()
    assert state is None and durable is None
