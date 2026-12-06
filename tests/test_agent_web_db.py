"""KG của Agent trên web, qua API và PostgreSQL: ôn kiến thức nền, quay lại bài gốc, chuyển concept."""
import os
from pathlib import Path
import sys
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from psycopg import sql

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'backend'))
from app import knowledge  # noqa: E402
from app.agent.approved_content import reference_answers  # noqa: E402
from app.db import connect  # noqa: E402
from app.main import app  # noqa: E402
from app.manage import migrate, seed  # noqa: E402
from app.member2_runtime import seed_member2, seed_team_expansion  # noqa: E402

N01, N02 = 'SK-N01-SIGNED-ADD', 'SK-N02-SIGNED-MUL'


@pytest.fixture(scope='module')
def database():
    if not os.getenv('RUN_DB_TESTS'):
        pytest.skip('PostgreSQL integration requires RUN_DB_TESTS=1')
    schema = 'test_agentweb_' + uuid4().hex
    with connect() as connection:
        connection.execute(sql.SQL('CREATE SCHEMA {}').format(sql.Identifier(schema)))
    with pytest.MonkeyPatch.context() as env:
        env.setenv('PGOPTIONS', '-c search_path=' + schema)
        for name, value in {'DEMO_MODE': 'true', 'TUTOR_ENABLED': 'true', 'TUTOR_RAG_MODE': 'no_rag',
                            'LLM_ENABLED': 'false', 'TUTOR_AGENT': 'rule', 'VALIDATOR_TIMEOUT_SECONDS': '3'}.items():
            env.setenv(name, value)
        try:
            with connect() as connection:
                migrate(connection)
                seed(connection)
                seed_member2(connection)
                seed_team_expansion(connection)
            yield
        finally:
            with connect() as connection:
                connection.execute(sql.SQL('DROP SCHEMA {} CASCADE').format(sql.Identifier(schema)))


@pytest.fixture
def learner(database):
    student = 'AGENTWEB-' + uuid4().hex
    with connect() as connection:
        connection.execute('INSERT INTO profiles(student_id,display_name) VALUES (%s,%s)', (student, 'Synthetic Agent web'))
    with TestClient(app) as client:
        token = client.post('/api/v1/demo/login', json={'demo_profile_id': student}).json()['access_token']
        yield client, {'Authorization': 'Bearer ' + token}, student


def known(student, skill_id, mastery, evidence_count):
    with connect() as connection:
        connection.execute('''INSERT INTO knowledge_states(student_id,skill_id,mastery,evidence_count,parameter_version)
            VALUES (%s,%s,%s,%s,%s)''', (student, skill_id, mastery, evidence_count, knowledge.VIETNAMESE_INIT_VERSION))


def call(learner, session, endpoint, **payload):
    client, headers, _ = learner
    body = {'request_id': str(uuid4()), 'expected_state_version': session['state_version'], **payload}
    response = client.post(f"/api/v1/sessions/{session['session_id']}/{endpoint}", headers=headers, json=body)
    assert response.status_code == 200, response.text
    return response.json()


def start(learner, concept):
    client, headers, student = learner
    response = client.post('/api/v1/sessions', headers=headers, json={
        'request_id': str(uuid4()), 'demo_profile_id': student, 'topic_id': 'TOPIC-' + concept})
    assert response.status_code == 201, response.text
    return response.json()


def send(learner, session, action='submit', steps=()):
    return call(learner, session, 'turns', action=action, steps=list(steps),
                opportunity_id=session['current_opportunity_id'])


def solve(learner, session):
    return send(learner, session, steps=reference_answers(session['problem']['problem_id']))


def test_review_a_prerequisite_concept_and_reopen_the_parent_problem(learner):
    known(learner[2], N01, 0.15, 3)
    session = start(learner, 'N02')
    parent = session['current_opportunity_id']
    turn = send(learner, session, steps=['7'])
    for _ in range(6):
        if turn['tutor']['move'] == 'review_prerequisite':
            break
        turn = send(learner, turn['session'], 'request_hint')
    assert turn['tutor']['move'] == 'review_prerequisite' and 'Thử bài tiếp' in turn['message']
    assert turn['session']['available_next'] >= 1

    review = call(learner, turn['session'], 'next')
    assert review['problem']['concept_id'] == 'N01' and review['move'] == 'review_prerequisite'
    back = solve(learner, review)
    assert back['assessment']['assessment_status'] == 'verified_correct'
    assert back['tutor']['move'] == 'return_to_parent'

    reopened = call(learner, back['session'], 'next')
    assert reopened['current_opportunity_id'] == parent and reopened['problem']['concept_id'] == 'N02'
    assert reopened['move'] == 'return_to_parent'
    assert len({t['opportunity_id'] for t in reopened['turns']}) == 2  # mở lại bài gốc, không tạo lần làm mới
    again = solve(learner, reopened)
    assert again['assessment']['assessment_status'] == 'verified_correct'


def test_a_ready_student_moves_to_the_next_concept(learner):
    known(learner[2], N02, 0.95, 5)
    known(learner[2], N01, 0.95, 5)
    session = start(learner, 'N02')
    first = solve(learner, session)
    second = solve(learner, call(learner, first['session'], 'next'))
    with connect() as connection:
        agents = [r['a'] for r in connection.execute('''SELECT pipeline->'policy'->'agent' AS a FROM turns
            WHERE session_id=%s ORDER BY created_at''', (session['session_id'],)).fetchall()]
    assert all(a and not a.get('error') for a in agents)  # cùng bộ tham số BKT với web: không lệch phiên bản
    assert second['tutor']['move'] == 'advance_concept' and 'chủ đề tiếp theo' in second['message']
    moved = call(learner, second['session'], 'next')
    assert moved['problem']['concept_id'] != 'N02' and moved['move'] == 'advance_concept'
    with connect() as connection:
        topic = connection.execute('SELECT topic_id FROM sessions WHERE session_id=%s', (session['session_id'],)).fetchone()
    assert topic['topic_id'] == 'TOPIC-N02'  # phiên vẫn ghi chủ đề bắt đầu


def test_without_an_agent_move_next_stays_in_the_session_topic(learner):
    session = start(learner, 'N02')
    wrong = send(learner, session, steps=['7'])
    assert wrong['tutor']['move'] is None
    following = call(learner, wrong['session'], 'next')
    assert following['problem']['concept_id'] == 'N02' and following['move'] is None
