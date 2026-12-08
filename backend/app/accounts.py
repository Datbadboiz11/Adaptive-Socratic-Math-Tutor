"""Student and teacher accounts: login, password change and the teacher dashboard API."""
import hashlib
import hmac
import re
import secrets
import unicodedata
from datetime import datetime, timedelta, timezone
from functools import lru_cache
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, Header

from app import sessions
from app.account_contracts import (
    AccountView, ChangePassword, ClassOverview, CreatedStudents, CreateStudents, LoginRequest, LoginResult,
    StudentCredentials, StudentSession, StudentStatus, SuggestedUsernames, TeacherStudent, UsernameSuggestions,
)
from app.agent.mastery import THRESHOLDS
from app.db import connect
from app.session_contracts import ProgressSummary, Report
from app.sessions import ApiError, bearer_hash

router = APIRouter(prefix='/api/v1', responses=sessions.router.responses)

TOKEN_HOURS = 24
MAX_FAILED_LOGINS = 5
LOCK_MINUTES = 5
WEAK_THRESHOLD = THRESHOLDS['bkt']['good']
USERNAME = re.compile(r'^[a-z0-9][a-z0-9._-]{2,39}$')
PASSWORD_ALPHABET = 'abcdefghjkmnpqrstuvwxyz23456789'
_SCRYPT = {'n': 2 ** 14, 'r': 8, 'p': 1}
_DUMMY_HASH = None


def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    digest = hashlib.scrypt(password.encode(), salt=salt, dklen=32, **_SCRYPT)
    return f"scrypt${_SCRYPT['n']}${_SCRYPT['r']}${_SCRYPT['p']}${salt.hex()}${digest.hex()}"


def verify_password(password: str, stored: str) -> bool:
    try:
        _, n, r, p, salt, expected = stored.split('$')
        digest = hashlib.scrypt(password.encode(), salt=bytes.fromhex(salt), n=int(n), r=int(r), p=int(p), dklen=32)
    except (ValueError, TypeError):
        return False
    return hmac.compare_digest(digest.hex(), expected)


def _dummy_hash() -> str:
    global _DUMMY_HASH
    _DUMMY_HASH = _DUMMY_HASH or hash_password(secrets.token_hex(8))
    return _DUMMY_HASH


def temporary_password() -> str:
    chars = ''.join(secrets.choice(PASSWORD_ALPHABET) for _ in range(10))
    return f'{chars[:5]}-{chars[5:]}'


def _ascii_words(name: str) -> list[str]:
    plain = unicodedata.normalize('NFD', name.replace('đ', 'd').replace('Đ', 'D'))
    plain = ''.join(c for c in plain if unicodedata.category(c) != 'Mn').lower()
    return re.findall(r'[a-z0-9]+', plain)


def base_username(display_name: str) -> str:
    """"Nguyễn Văn An" → "an.nguyen": given name, then family name."""
    words = _ascii_words(display_name)
    base = f'{words[-1]}.{words[0]}' if len(words) > 1 else (words[0] if words else 'hocsinh')
    return (base if len(base) >= 3 else f'hs.{base}')[:30]


def unique_usernames(connection, display_names: list[str], taken: set[str] | None = None) -> list[str]:
    taken = set(taken or ())
    out = []
    for name in display_names:
        base = base_username(name)
        existing = {row['username'] for row in connection.execute(
            "SELECT username FROM accounts WHERE username=%s OR username LIKE %s", (base, base + '%'))}
        candidate, n = base, 1
        while candidate in existing or candidate in taken:
            n += 1
            candidate = f'{base}{n}'
        taken.add(candidate)
        out.append(candidate)
    return out


def account_view(row) -> AccountView:
    return AccountView(account_id=row['account_id'], username=row['username'], display_name=row['display_name'],
                       role=row['role'], student_id=row['student_id'], must_change_password=row['must_change_password'])


def create_account(connection, *, username, display_name, role, password, must_change_password=True,
                   student_id=None, teacher_id=None):
    if not USERNAME.match(username):
        raise ApiError(422, 'invalid_username', f'Tên đăng nhập "{username}" chỉ được gồm chữ thường không dấu, số, ".", "-", "_" và dài 3–40 ký tự.')
    if role == 'student' and student_id is None:
        student_id = f'STU-{uuid4().hex[:16]}'
        connection.execute('INSERT INTO profiles(student_id,display_name) VALUES (%s,%s)', (student_id, display_name))
    account_id = uuid4()
    connection.execute('''INSERT INTO accounts(account_id,username,password_hash,role,display_name,student_id,
        must_change_password) VALUES (%s,%s,%s,%s,%s,%s,%s)''',
        (account_id, username, hash_password(password), role, display_name, student_id, must_change_password))
    if teacher_id:
        connection.execute('INSERT INTO teacher_students(teacher_id,student_account_id) VALUES (%s,%s)',
                           (teacher_id, account_id))
    return account_id


def current_account(authorization: str | None = Header(default=None)):
    token_hash = bearer_hash(authorization)
    with connect() as connection:
        row = connection.execute('''SELECT a.* FROM auth_tokens t JOIN accounts a USING(account_id)
            WHERE t.token_hash=%s AND t.expires_at>now() AND NOT a.disabled''', (token_hash,)).fetchone()
    if not row:
        raise ApiError(401, 'unauthorized', 'Phiên đăng nhập đã hết hạn. Hãy đăng nhập lại.')
    return row


def teacher(account=Depends(current_account)):
    if account['role'] != 'teacher':
        raise ApiError(403, 'forbidden', 'Chức năng này dành cho giáo viên.')
    if account['must_change_password']:
        raise ApiError(403, 'password_change_required', 'Hãy đổi mật khẩu trước khi tiếp tục.')
    return account['account_id']


@router.post('/auth/login', response_model=LoginResult)
def login(body: LoginRequest):
    username = body.username.strip().lower()
    with connect() as connection:
        row = connection.execute('SELECT * FROM accounts WHERE username=%s FOR UPDATE', (username,)).fetchone()
        if row and row['locked_until'] and row['locked_until'] > datetime.now(timezone.utc):
            raise ApiError(429, 'too_many_attempts', f'Đăng nhập sai quá nhiều lần. Hãy thử lại sau {LOCK_MINUTES} phút.')
        ok = verify_password(body.password, row['password_hash'] if row else _dummy_hash())
        if not row or not ok or row['disabled']:
            if row and not ok:
                failed = row['failed_logins'] + 1
                locked = failed >= MAX_FAILED_LOGINS
                connection.execute('UPDATE accounts SET failed_logins=%s,locked_until=%s WHERE account_id=%s',
                                   (0 if locked else failed,
                                    datetime.now(timezone.utc) + timedelta(minutes=LOCK_MINUTES) if locked else None,
                                    row['account_id']))
            # Commit the failure count before rejecting.
            connection.commit()
            raise ApiError(401, 'invalid_credentials', 'Tên đăng nhập hoặc mật khẩu không đúng.')
        token = secrets.token_urlsafe(32)
        connection.execute('UPDATE accounts SET failed_logins=0,locked_until=NULL WHERE account_id=%s', (row['account_id'],))
        connection.execute('DELETE FROM auth_tokens WHERE expires_at<now()')
        connection.execute('INSERT INTO auth_tokens VALUES (%s,%s,%s)',
                           (hashlib.sha256(token.encode()).hexdigest(), row['account_id'],
                            datetime.now(timezone.utc) + timedelta(hours=TOKEN_HOURS)))
    return LoginResult(access_token=token, account=account_view(row))


@router.post('/auth/logout')
def logout(authorization: str | None = Header(default=None)):
    with connect() as connection:
        connection.execute('DELETE FROM auth_tokens WHERE token_hash=%s', (bearer_hash(authorization),))
    return {'status': 'logged_out'}


@router.get('/auth/me', response_model=AccountView)
def me(account=Depends(current_account)):
    return account_view(account)


@router.post('/auth/password', response_model=AccountView)
def change_password(body: ChangePassword, account=Depends(current_account),
                    authorization: str | None = Header(default=None)):
    if not verify_password(body.current_password, account['password_hash']):
        raise ApiError(400, 'invalid_password', 'Mật khẩu hiện tại không đúng.')
    if body.new_password == body.current_password:
        raise ApiError(422, 'password_unchanged', 'Mật khẩu mới phải khác mật khẩu hiện tại.')
    with connect() as connection:
        row = connection.execute('''UPDATE accounts SET password_hash=%s,must_change_password=false
            WHERE account_id=%s RETURNING *''', (hash_password(body.new_password), account['account_id'])).fetchone()
        connection.execute('DELETE FROM auth_tokens WHERE account_id=%s AND token_hash<>%s',
                           (account['account_id'], bearer_hash(authorization)))
    return account_view(row)


def owned_student(connection, teacher_id, account_id):
    row = connection.execute('''SELECT a.* FROM teacher_students ts JOIN accounts a ON a.account_id=ts.student_account_id
        WHERE ts.teacher_id=%s AND ts.student_account_id=%s''', (teacher_id, account_id)).fetchone()
    if not row:
        raise ApiError(404, 'not_found', 'Không tìm thấy học sinh trong lớp của bạn.')
    return row


@router.post('/teacher/username-suggestions', response_model=SuggestedUsernames)
def suggest_usernames(body: UsernameSuggestions, teacher_id=Depends(teacher)):
    with connect() as connection:
        return SuggestedUsernames(usernames=unique_usernames(connection, body.display_names))


@router.post('/teacher/students', response_model=CreatedStudents, status_code=201)
def create_students(body: CreateStudents, teacher_id=Depends(teacher)):
    given = [s.username.strip().lower() for s in body.students if s.username and s.username.strip()]
    if len(given) != len(set(given)):
        raise ApiError(409, 'username_taken', 'Danh sách có tên đăng nhập bị trùng.')
    with connect() as connection:
        if given and (taken := connection.execute('SELECT username FROM accounts WHERE username=ANY(%s)', (given,)).fetchall()):
            raise ApiError(409, 'username_taken', 'Tên đăng nhập đã có người dùng: ' + ', '.join(r['username'] for r in taken))
        missing = [s.display_name for s in body.students if not (s.username and s.username.strip())]
        generated = iter(unique_usernames(connection, missing, set(given)))
        created = []
        for student in body.students:
            username = student.username.strip().lower() if student.username and student.username.strip() else next(generated)
            password = temporary_password()
            account_id = create_account(connection, username=username, display_name=student.display_name.strip(),
                                        role='student', password=password, teacher_id=teacher_id)
            created.append(StudentCredentials(account_id=account_id, display_name=student.display_name.strip(),
                                              username=username, temporary_password=password))
    return CreatedStudents(created=created)


@router.post('/teacher/students/{account_id}/reset-password', response_model=StudentCredentials)
def reset_password(account_id: UUID, teacher_id=Depends(teacher)):
    password = temporary_password()
    with connect() as connection:
        row = owned_student(connection, teacher_id, account_id)
        connection.execute('''UPDATE accounts SET password_hash=%s,must_change_password=true,failed_logins=0,
            locked_until=NULL WHERE account_id=%s''', (hash_password(password), account_id))
        connection.execute('DELETE FROM auth_tokens WHERE account_id=%s', (account_id,))
    return StudentCredentials(account_id=account_id, display_name=row['display_name'], username=row['username'],
                              temporary_password=password)


@router.post('/teacher/students/{account_id}/status', response_model=TeacherStudent)
def set_status(account_id: UUID, body: StudentStatus, teacher_id=Depends(teacher)):
    with connect() as connection:
        owned_student(connection, teacher_id, account_id)
        connection.execute('UPDATE accounts SET disabled=%s WHERE account_id=%s', (body.disabled, account_id))
        if body.disabled:
            connection.execute('DELETE FROM auth_tokens WHERE account_id=%s', (account_id,))
        return next(s for s in class_students(connection, teacher_id) if s.account_id == account_id)


def class_students(connection, teacher_id) -> list[TeacherStudent]:
    rows = connection.execute('''SELECT a.account_id,a.student_id,a.username,a.display_name,a.disabled,
            a.must_change_password,a.created_at,
            (SELECT count(*)::int FROM sessions s WHERE s.student_id=a.student_id) AS session_count,
            (SELECT max(s.updated_at) FROM sessions s WHERE s.student_id=a.student_id) AS last_active_at,
            (SELECT count(*)::int FROM student_skill_progress p WHERE p.student_id=a.student_id
                AND p.independent_observations>=3 AND p.mastery IS NOT NULL) AS estimated_skills,
            (SELECT count(*)::int FROM student_skill_progress p WHERE p.student_id=a.student_id
                AND p.independent_observations>=3 AND p.mastery<%s) AS weak_skills,
            (SELECT avg(p.mastery) FROM student_skill_progress p WHERE p.student_id=a.student_id
                AND p.independent_observations>=3) AS mean_mastery
        FROM teacher_students ts JOIN accounts a ON a.account_id=ts.student_account_id
        WHERE ts.teacher_id=%s ORDER BY a.display_name,a.username''', (WEAK_THRESHOLD, teacher_id)).fetchall()
    return [TeacherStudent(**row) for row in rows]


@lru_cache(maxsize=1)
def _misconception_titles() -> dict[str, str]:
    from app.misconceptions import MISCONCEPTION_CATALOG
    titles = {}
    for items in MISCONCEPTION_CATALOG.values():
        for item in items:
            for key in (item['error_id'], *item['trace_aliases']):
                titles.setdefault(key, item['description'])
    return titles


@router.get('/teacher/students', response_model=list[TeacherStudent])
def list_students(teacher_id=Depends(teacher)):
    with connect() as connection:
        return class_students(connection, teacher_id)


@router.get('/teacher/overview', response_model=ClassOverview)
def overview(teacher_id=Depends(teacher)):
    labels = sessions._progress_skill_labels()
    with connect() as connection:
        students = connection.execute('''SELECT a.student_id FROM teacher_students ts
            JOIN accounts a ON a.account_id=ts.student_account_id WHERE ts.teacher_id=%s''', (teacher_id,)).fetchall()
        ids = [row['student_id'] for row in students]
        active = connection.execute('''SELECT count(DISTINCT student_id)::int AS n FROM sessions
            WHERE student_id=ANY(%s) AND updated_at>now()-interval '7 days' ''', (ids,)).fetchone()['n']
        skills = connection.execute('''SELECT skill_id,
                count(*) FILTER (WHERE independent_observations>=3 AND mastery IS NOT NULL)::int AS students_estimated,
                count(*) FILTER (WHERE independent_observations>=3 AND mastery<%s)::int AS students_weak,
                avg(mastery) FILTER (WHERE independent_observations>=3) AS mean_mastery
            FROM student_skill_progress WHERE student_id=ANY(%s) GROUP BY skill_id
            ORDER BY 3 DESC,4 NULLS LAST,skill_id''', (WEAK_THRESHOLD, ids)).fetchall()
        misconceptions = connection.execute('''SELECT misconception_id,skill_id,count(DISTINCT student_id)::int AS students
            FROM student_hypotheses WHERE student_id=ANY(%s) AND status IN ('suspected','supported')
            GROUP BY misconception_id,skill_id ORDER BY 3 DESC,1 LIMIT 10''', (ids,)).fetchall()
    titles = _misconception_titles()
    return ClassOverview(
        student_count=len(ids), active_last_7_days=active, weak_threshold=WEAK_THRESHOLD,
        skills=[dict(row, concept_id=labels.get(row['skill_id'], {}).get('concept_id', row['skill_id'].split('-')[1]),
                     title=labels.get(row['skill_id'], {}).get('title', row['skill_id'])) for row in skills],
        misconceptions=[dict(row, title=titles.get(row['misconception_id'], row['misconception_id']))
                        for row in misconceptions])


@router.get('/teacher/students/{account_id}/progress', response_model=ProgressSummary)
def student_progress(account_id: UUID, teacher_id=Depends(teacher)):
    with connect() as connection:
        student_id = owned_student(connection, teacher_id, account_id)['student_id']
    summary = sessions.progress_summary(student_id)
    titles = _misconception_titles()
    summary['hypotheses'] = [dict(h, title=titles.get(h['misconception_id'], h['misconception_id']))
                             for h in summary['hypotheses']]
    return summary


@router.get('/teacher/students/{account_id}/sessions', response_model=list[StudentSession])
def student_sessions(account_id: UUID, teacher_id=Depends(teacher)):
    with connect() as connection:
        student_id = owned_student(connection, teacher_id, account_id)['student_id']
    fields = StudentSession.model_fields
    return [StudentSession(**{k: row[k] for k in fields}) for row in sessions.history(student_id)]


@router.get('/teacher/students/{account_id}/sessions/{session_id}/report', response_model=Report)
def student_report(account_id: UUID, session_id: UUID, teacher_id=Depends(teacher)):
    with connect() as connection:
        student_id = owned_student(connection, teacher_id, account_id)['student_id']
    return sessions.get_report(session_id, student_id)


def seed_demo_accounts(connection) -> int:
    """Demo teacher and students with known passwords; only for DEMO_MODE."""
    demo = [('giaovien', 'Cô Lan · giáo viên demo', 'teacher', 'giaovien123', None),
            ('minhanh', 'Minh Anh · hồ sơ demo', 'student', 'hocsinh123', 'DEMO-STUDENT-01'),
            ('giahuy', 'Gia Huy · hồ sơ demo', 'student', 'hocsinh123', 'DEMO-STUDENT-02')]
    connection.execute('SELECT pg_advisory_xact_lock(791203)')
    teacher_row = connection.execute("SELECT account_id FROM accounts WHERE username='giaovien'").fetchone()
    teacher_id = teacher_row['account_id'] if teacher_row else None
    inserted = 0
    for username, name, role, password, student_id in demo:
        if connection.execute('SELECT 1 FROM accounts WHERE username=%s', (username,)).fetchone():
            continue
        if student_id and connection.execute('SELECT 1 FROM accounts WHERE student_id=%s', (student_id,)).fetchone():
            continue
        account_id = create_account(connection, username=username, display_name=name, role=role, password=password,
                                    must_change_password=False, student_id=student_id,
                                    teacher_id=teacher_id if role == 'student' else None)
        teacher_id = account_id if role == 'teacher' else teacher_id
        inserted += 1
    return inserted
