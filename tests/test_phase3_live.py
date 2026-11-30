"""PostgreSQL API acceptance for 40-concept grading and durable progress."""
import json
import os
from pathlib import Path
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from psycopg import sql

ROOT = Path(__file__).resolve().parents[1]
import sys
sys.path.insert(0, str(ROOT / 'backend'))

from app.db import connect
from app.main import app
from app.manage import migrate, seed
from app.member2_runtime import seed_member1, seed_member2, seed_member3


pytestmark = pytest.mark.skipif(
    not os.getenv('RUN_DB_TESTS'), reason='PostgreSQL integration requires RUN_DB_TESTS=1',
)


@pytest.fixture(scope='module', autouse=True)
def database():
    schema = 'test_phase3_live_' + uuid4().hex
    keys = ('PGOPTIONS', 'DEMO_MODE', 'TUTOR_ENABLED', 'LLM_ENABLED', 'TUTOR_RAG_MODE')
    original = {key: os.getenv(key) for key in keys}
    with connect() as connection:
        connection.execute(sql.SQL('CREATE SCHEMA {}').format(sql.Identifier(schema)))
    os.environ.update(PGOPTIONS=f'-c search_path={schema}', DEMO_MODE='true', TUTOR_ENABLED='true',
                      LLM_ENABLED='false', TUTOR_RAG_MODE='no_rag')
    try:
        with connect() as connection:
            migrate(connection)
            seed(connection)
            assert seed_member1(connection)['problems'] == 78
            assert seed_member2(connection)['problems'] == 78
            assert seed_member3(connection)['problems'] == 84
        yield
    finally:
        for key, value in original.items():
            if value is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = value
        with connect() as connection:
            connection.execute(sql.SQL('DROP SCHEMA {} CASCADE').format(sql.Identifier(schema)))


def test_all_topics_stepwise_grading_and_progress_survive_reload():
    student = 'STAGE3-' + uuid4().hex
    references = {}
    for release in ('member1-original.v1', 'member2-original.v2', 'member3-original.v1'):
        bank = json.loads((ROOT / 'content' / 'authoring' / 'batches' / release / 'approved-bank.json').read_text(encoding='utf-8'))
        for pack in bank['packs']:
            for problem in pack['problems']:
                references[problem['case_id']] = problem['reference_steps']

    with connect() as connection:
        connection.execute('INSERT INTO profiles(student_id,display_name) VALUES (%s,%s)', (student, 'Stage 3 test'))
    with TestClient(app) as client:
        token = client.post('/api/v1/demo/login', json={'demo_profile_id': student}).json()['access_token']
        headers = {'Authorization': 'Bearer ' + token}
        topics = client.get('/api/v1/topics', headers=headers)
        assert topics.status_code == 200
        rows = topics.json()
        ready = [row for row in rows if row['tutoring_ready']]
        assert len(ready) == 40
        assert all(row['validator_available'] for row in ready)

        created = client.post('/api/v1/sessions', headers=headers, json={
            'request_id': str(uuid4()), 'demo_profile_id': student, 'topic_id': 'TOPIC-E02',
        })
        assert created.status_code == 201, created.text
        session = created.json()

        for index in range(3):
            problem = session['problem']
            response = client.post(f"/api/v1/sessions/{session['session_id']}/turns", headers=headers, json={
                'request_id': str(uuid4()), 'expected_state_version': session['state_version'],
                'opportunity_id': session['current_opportunity_id'], 'action': 'submit',
                'steps': references[problem['problem_id']],
            })
            assert response.status_code == 200, response.text
            turn = response.json()
            assert turn['assessment']['assessment_status'] == 'verified_correct'
            assert turn['assessment']['validator_version'] == 'g2-v1'
            assert turn['observation']['parameter_version'] == 'vn-init-1.0.0'
            session = turn['session']

            summary = client.get('/api/v1/progress', headers=headers)
            assert summary.status_code == 200, summary.text
            current = next(skill for skill in summary.json()['skills']
                           if skill['skill_id'] == problem['primary_skill_id'])
            assert current['title'] and current['concept_id'] == 'E02'
            assert current['evidence_count'] == index + 1
            if index < 2:
                assert current['status'] == 'insufficient_data'
                session = client.post(f"/api/v1/sessions/{session['session_id']}/next", headers=headers, json={
                    'request_id': str(uuid4()), 'expected_state_version': session['state_version'],
                }).json()
        summary = client.get('/api/v1/progress', headers=headers).json()
        assert current['evidence_count'] == 3
        estimated = next(skill for skill in summary['skills'] if skill['skill_id'] == current['skill_id'])
        assert estimated['status'] == 'estimated' and estimated['mastery'] is not None
        assert estimated['evidence_count'] == 3

        # `linear_equations.v1.json` remains a legacy demo topic beside the
        # 40 released authored concepts; every released concept must open.
        for row in ready:
            opened = client.post('/api/v1/sessions', headers=headers, json={
                'request_id': str(uuid4()), 'demo_profile_id': student,
                'topic_id': row['topic_id'],
            })
            assert opened.status_code == 201, f"{row['topic_id']}: {opened.text}"
            assert opened.json()['tutoring_enabled'] is True
