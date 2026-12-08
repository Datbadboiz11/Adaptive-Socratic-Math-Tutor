"""Accounts, login and the teacher dashboard on an isolated PostgreSQL schema."""
import os
from pathlib import Path
import sys
from uuid import uuid4

from psycopg import sql
import pytest
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'backend'))
from app.main import app
from app.db import connect
from app.manage import migrate, seed
from app import accounts

pytestmark = pytest.mark.skipif(not os.environ.get('RUN_DB_TESTS'), reason='Set RUN_DB_TESTS=1 and PostgreSQL connection variables')


@pytest.fixture(scope='module', autouse=True)
def isolated_schema():
    schema = 'test_accounts_' + uuid4().hex
    original = {key: os.environ.get(key) for key in ('PGOPTIONS', 'DEMO_MODE', 'TUTOR_ENABLED')}
    with connect() as c:
        c.execute(sql.SQL('CREATE SCHEMA {}').format(sql.Identifier(schema)))
    os.environ.update(PGOPTIONS=f'-c search_path={schema}', DEMO_MODE='true', TUTOR_ENABLED='false')
    try:
        with connect() as c:
            migrate(c)
            seed(c)
            assert accounts.seed_demo_accounts(c) == 3
            assert accounts.seed_demo_accounts(c) == 0
        yield
    finally:
        for key, value in original.items():
            if value is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = value
        assert schema.startswith('test_accounts_')
        with connect() as c:
            c.execute(sql.SQL('DROP SCHEMA {} CASCADE').format(sql.Identifier(schema)))


@pytest.fixture
def client():
    with TestClient(app) as c:
        yield c


def login(client, username, password, status=200):
    response = client.post('/api/v1/auth/login', json={'username': username, 'password': password})
    assert response.status_code == status, response.text
    return response.json()


def bearer(result):
    return {'Authorization': 'Bearer ' + result['access_token']}


def teacher_headers(client):
    return bearer(login(client, 'giaovien', 'giaovien123'))


def create_students(client, headers, students, status=201):
    response = client.post('/api/v1/teacher/students', headers=headers, json={'students': students})
    assert response.status_code == status, response.text
    return response.json()


def activate(client, credentials, new_password='matkhaumoi1'):
    first = bearer(login(client, credentials['username'], credentials['temporary_password']))
    response = client.post('/api/v1/auth/password', headers=first,
                           json={'current_password': credentials['temporary_password'], 'new_password': new_password})
    assert response.status_code == 200, response.text
    return first


def test_demo_accounts_log_in_with_their_role(client):
    teacher = login(client, 'GiaoVien', 'giaovien123')
    assert teacher['account']['role'] == 'teacher' and not teacher['account']['must_change_password']
    student = login(client, 'minhanh', 'hocsinh123')
    assert student['account']['student_id'] == 'DEMO-STUDENT-01'
    assert client.get('/api/v1/me', headers=bearer(student)).json()['student_id'] == 'DEMO-STUDENT-01'
    assert client.get('/api/v1/auth/me', headers=bearer(teacher)).json()['username'] == 'giaovien'


def test_wrong_password_and_unknown_user_look_the_same_and_lock_after_five_failures(client):
    credentials = create_students(client, teacher_headers(client), [{'display_name': 'Khóa Thử'}])['created'][0]
    unknown = login(client, 'khong-ton-tai', 'x', status=401)
    wrong = login(client, credentials['username'], 'sai-mat-khau', status=401)
    assert unknown['code'] == wrong['code'] == 'invalid_credentials' and unknown['message'] == wrong['message']
    for _ in range(4):
        login(client, credentials['username'], 'sai-mat-khau', status=401)
    assert login(client, credentials['username'], credentials['temporary_password'], status=429)['code'] == 'too_many_attempts'


def test_teacher_creates_one_or_many_students_with_unique_usernames(client):
    headers = teacher_headers(client)
    one = create_students(client, headers, [{'display_name': 'Nguyễn Văn An', 'username': 'an.nva'}])['created']
    assert one[0]['username'] == 'an.nva'
    many = create_students(client, headers, [{'display_name': 'Nguyễn Văn An'}, {'display_name': 'Nguyễn Văn An'},
                                             {'display_name': 'Đỗ Thị Hằng'}])['created']
    assert [s['username'] for s in many] == ['an.nguyen', 'an.nguyen2', 'hang.do']
    assert all(len(s['temporary_password']) == 11 for s in many)
    taken = create_students(client, headers, [{'display_name': 'Trùng', 'username': 'an.nva'}], status=409)
    assert taken['code'] == 'username_taken'
    suggested = client.post('/api/v1/teacher/username-suggestions', headers=headers,
                            json={'display_names': ['Nguyễn Văn An']}).json()
    assert suggested['usernames'] == ['an.nguyen3']
    usernames = {s['username'] for s in client.get('/api/v1/teacher/students', headers=headers).json()}
    assert {'minhanh', 'giahuy', 'an.nva', 'an.nguyen', 'an.nguyen2', 'hang.do'} <= usernames


def test_new_student_must_change_password_before_learning(client):
    credentials = create_students(client, teacher_headers(client), [{'display_name': 'Lần Đầu'}])['created'][0]
    first = bearer(login(client, credentials['username'], credentials['temporary_password']))
    assert client.get('/api/v1/topics', headers=first).json()['code'] == 'password_change_required'
    other = bearer(login(client, credentials['username'], credentials['temporary_password']))
    short = client.post('/api/v1/auth/password', headers=first,
                        json={'current_password': credentials['temporary_password'], 'new_password': 'ngan'})
    assert short.status_code == 422
    wrong = client.post('/api/v1/auth/password', headers=first,
                        json={'current_password': 'sai', 'new_password': 'matkhaumoi1'})
    assert wrong.status_code == 400
    response = client.post('/api/v1/auth/password', headers=first,
                           json={'current_password': credentials['temporary_password'], 'new_password': 'matkhaumoi1'})
    assert response.status_code == 200 and not response.json()['must_change_password']
    assert client.get('/api/v1/topics', headers=first).status_code == 200
    assert client.get('/api/v1/topics', headers=other).status_code == 401
    login(client, credentials['username'], credentials['temporary_password'], status=401)
    login(client, credentials['username'], 'matkhaumoi1')


def test_roles_cannot_use_each_others_api(client):
    teacher = teacher_headers(client)
    student = bearer(login(client, 'giahuy', 'hocsinh123'))
    assert client.get('/api/v1/teacher/students', headers=student).json()['code'] == 'forbidden'
    assert client.get('/api/v1/topics', headers=teacher).json()['code'] == 'forbidden'
    assert client.get('/api/v1/teacher/students').status_code == 401


def test_teacher_only_sees_own_students(client):
    with connect() as c:
        accounts.create_account(c, username='gv.khac', display_name='Giáo viên khác', role='teacher',
                                password='matkhau-gv2', must_change_password=False)
    other = bearer(login(client, 'gv.khac', 'matkhau-gv2'))
    assert client.get('/api/v1/teacher/students', headers=other).json() == []
    assert client.get('/api/v1/teacher/overview', headers=other).json()['student_count'] == 0
    demo_student = next(s for s in client.get('/api/v1/teacher/students', headers=teacher_headers(client)).json()
                        if s['username'] == 'minhanh')
    for path in ('progress', 'sessions'):
        assert client.get(f"/api/v1/teacher/students/{demo_student['account_id']}/{path}", headers=other).status_code == 404
    assert client.post(f"/api/v1/teacher/students/{demo_student['account_id']}/reset-password",
                       headers=other).status_code == 404


def test_reset_password_and_disable_revoke_existing_logins(client):
    teacher = teacher_headers(client)
    credentials = create_students(client, teacher, [{'display_name': 'Quên Mật Khẩu'}])['created'][0]
    student = activate(client, credentials)
    reset = client.post(f"/api/v1/teacher/students/{credentials['account_id']}/reset-password", headers=teacher).json()
    assert reset['temporary_password'] != credentials['temporary_password']
    assert client.get('/api/v1/auth/me', headers=student).status_code == 401
    login(client, credentials['username'], 'matkhaumoi1', status=401)
    again = activate(client, reset, new_password='matkhaumoi2')
    status = client.post(f"/api/v1/teacher/students/{credentials['account_id']}/status", headers=teacher,
                         json={'disabled': True})
    assert status.json()['disabled'] is True
    assert client.get('/api/v1/auth/me', headers=again).status_code == 401
    login(client, credentials['username'], 'matkhaumoi2', status=401)
    client.post(f"/api/v1/teacher/students/{credentials['account_id']}/status", headers=teacher, json={'disabled': False})
    login(client, credentials['username'], 'matkhaumoi2')


def test_teacher_reads_student_sessions_progress_and_report(client):
    teacher = teacher_headers(client)
    credentials = create_students(client, teacher, [{'display_name': 'Có Phiên'}])['created'][0]
    student = activate(client, credentials)
    me = client.get('/api/v1/me', headers=student).json()
    created = client.post('/api/v1/sessions', headers=student, json={
        'request_id': str(uuid4()), 'demo_profile_id': me['student_id'], 'topic_id': 'TOPIC-LINEAR-01'})
    assert created.status_code == 201, created.text
    session_id = created.json()['session_id']
    base = f"/api/v1/teacher/students/{credentials['account_id']}"
    sessions = client.get(base + '/sessions', headers=teacher).json()
    assert [s['session_id'] for s in sessions] == [session_id]
    assert client.get(base + '/progress', headers=teacher).json()['session_count'] == 1
    report = client.get(f'{base}/sessions/{session_id}/report', headers=teacher)
    assert report.status_code == 200, report.text
    row = next(s for s in client.get('/api/v1/teacher/students', headers=teacher).json()
               if s['account_id'] == credentials['account_id'])
    assert row['session_count'] == 1 and row['last_active_at']
    overview = client.get('/api/v1/teacher/overview', headers=teacher).json()
    assert overview['active_last_7_days'] >= 1 and overview['weak_threshold'] == 0.6


def test_logout_ends_the_login(client):
    result = login(client, 'giahuy', 'hocsinh123')
    assert client.post('/api/v1/auth/logout', headers=bearer(result)).status_code == 200
    assert client.get('/api/v1/me', headers=bearer(result)).status_code == 401
