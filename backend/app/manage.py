"""Versioned migrations and immutable, repeatable content seed. No destructive reset."""
import argparse
import hashlib
import json
from pathlib import Path

from psycopg.types.json import Jsonb
from app.db import connect
from app.contracts import ContentBank
from app import knowledge

BASE = Path(__file__).resolve().parents[1]
CONTENT = BASE.parent / 'content' / 'linear_equations.v1.json'


def digest(value):
    return hashlib.sha256(json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(',', ':')).encode()).hexdigest()


def migrate(connection):
    connection.execute("SELECT pg_advisory_xact_lock(791201)")
    connection.execute('CREATE TABLE IF NOT EXISTS schema_migrations (name text PRIMARY KEY, checksum text NOT NULL, applied_at timestamptz NOT NULL DEFAULT now())')
    applied = []
    for path in sorted((BASE / 'migrations').glob('*.sql')):
        sql = path.read_text(encoding='utf-8')
        checksum = hashlib.sha256(sql.encode()).hexdigest()
        old = connection.execute('SELECT checksum FROM schema_migrations WHERE name=%s', (path.name,)).fetchone()
        if old:
            if old['checksum'] != checksum:
                raise ValueError(f'Migration changed after application: {path.name}')
            continue
        connection.execute(sql)
        connection.execute('INSERT INTO schema_migrations(name,checksum) VALUES (%s,%s)', (path.name, checksum))
        applied.append(path.name)
    return applied


def seed(connection, path=CONTENT):
    bank = ContentBank.model_validate_json(path.read_text(encoding='utf-8'))
    connection.execute('SELECT pg_advisory_xact_lock(791202)')
    connection.execute('INSERT INTO topics VALUES (%s,%s) ON CONFLICT DO NOTHING', (bank.topic_id, bank.title))
    for student, name in [('DEMO-STUDENT-01', 'Minh Anh · hồ sơ demo'), ('DEMO-STUDENT-02', 'Gia Huy · hồ sơ demo')]:
        connection.execute('INSERT INTO profiles(student_id,display_name) VALUES (%s,%s) ON CONFLICT DO NOTHING', (student, name))
    inserted = sum(seed_problem(connection, bank.topic_id, problem.source_group,
                                problem.to_public().model_dump(mode='json'), problem.model_dump(mode='json'))
                   for problem in bank.problems)
    bkt_inserted = seed_bkt_parameters(connection)
    bkt_vietnamese_inserted = seed_bkt_vietnamese_parameters(connection)
    return {'inserted': inserted, 'total_in_bank': len(bank.problems),
            'bkt_parameter_rows_inserted': bkt_inserted,
            'bkt_vietnamese_parameter_rows_inserted': bkt_vietnamese_inserted,
            'human_review': 'unchanged'}


def seed_bkt_parameters(connection, path=None):
    """Register the bootstrap row once and reject edits to an already-used version."""
    parameter_path = path or (BASE.parent / 'content' / 'bkt.bootstrap.v1.json')
    data = json.loads(parameter_path.read_text(encoding='utf-8'))
    params = knowledge._validated_parameter_row(data)
    source_description = data.get('source') or 'Source description not supplied.'
    limitations = data.get('limitations', '')
    metadata = {
        'source_skill_id': data.get('skill_id'),
        'formula_reference': data.get('formula_reference'),
        'rationale': data.get('rationale'),
    }
    inserted = connection.execute(
        '''INSERT INTO bkt_parameter_versions
           (parameter_version,skill_id,prior,learn,guess,slip,forget,source_type,
            source_description,limitations,metadata)
           VALUES (%s,'__default__',%s,%s,%s,%s,%s,'bootstrap',%s,%s,%s)
           ON CONFLICT (parameter_version,skill_id) DO NOTHING''',
        (params['parameter_version'], params['prior'], params['learn'], params['guess'],
         params['slip'], params['forget'], source_description, limitations, Jsonb(metadata)),
    ).rowcount
    saved = connection.execute(
        '''SELECT prior,learn,guess,slip,forget,source_type,source_description,limitations,metadata
           FROM bkt_parameter_versions WHERE parameter_version=%s AND skill_id='__default__' ''',
        (params['parameter_version'],),
    ).fetchone()
    expected = {
        'prior': params['prior'], 'learn': params['learn'], 'guess': params['guess'],
        'slip': params['slip'], 'forget': params['forget'], 'source_type': 'bootstrap',
        'source_description': source_description, 'limitations': limitations,
        'metadata': metadata,
    }
    if not saved or any(saved[key] != value for key, value in expected.items()):
        raise ValueError(
            f"BKT parameters are immutable for {params['parameter_version']}/__default__; "
            "create a new parameter_version instead"
        )
    return inserted


def seed_bkt_vietnamese_parameters(connection, path=None):
    """Register all 40 immutable concept-specific g2 initialization rows."""
    parameter_path = path or (BASE.parent / 'content' / 'bkt.vietnamese_init.v1.json')
    data = json.loads(parameter_path.read_text(encoding='utf-8'))
    parameter_set = knowledge.load_parameter_set(parameter_path)
    source_rows = {
        row['vietnamese_skill_id']: row for row in data.get('skills', [])
        if isinstance(row, dict) and isinstance(row.get('vietnamese_skill_id'), str)
    }
    if set(source_rows) != set(parameter_set['skills']):
        raise ValueError('Vietnamese BKT source rows do not match the validated skill map')
    limitations = '; '.join(data.get('limitations', []))
    inserted = 0
    for skill_id, params in parameter_set['skills'].items():
        source = source_rows[skill_id]
        source_type = source.get('source')
        if source_type not in ('assistments_mapped', 'default_pooled'):
            raise ValueError(f'Unsupported Vietnamese BKT source type for {skill_id}')
        metadata = {
            'vietnamese_concept_id': source.get('vietnamese_concept_id'),
            'source_parameter_basis': source.get('source_parameter_basis'),
            'assistments_raw_skill': source.get('assistments_raw_skill'),
            'compatibility': source.get('compatibility'),
            'rationale': source.get('rationale'),
            'source_mapping_version': data.get('source_mapping_version'),
        }
        description = source.get('rationale') or data.get('source_mapping_version') or 'Vietnamese initialization'
        inserted += connection.execute(
            '''INSERT INTO bkt_parameter_versions
               (parameter_version,skill_id,prior,learn,guess,slip,forget,source_type,
                source_description,limitations,metadata)
               VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
               ON CONFLICT (parameter_version,skill_id) DO NOTHING''',
            (parameter_set['parameter_version'], skill_id, params['prior'], params['learn'],
             params['guess'], params['slip'], params['forget'], source_type,
             description, limitations, Jsonb(metadata)),
        ).rowcount
        saved = connection.execute(
            '''SELECT prior,learn,guess,slip,forget,source_type,source_description,limitations,metadata
               FROM bkt_parameter_versions WHERE parameter_version=%s AND skill_id=%s''',
            (parameter_set['parameter_version'], skill_id),
        ).fetchone()
        expected = {
            'prior': params['prior'], 'learn': params['learn'], 'guess': params['guess'],
            'slip': params['slip'], 'forget': params['forget'], 'source_type': source_type,
            'source_description': description, 'limitations': limitations, 'metadata': metadata,
        }
        if not saved or any(saved[key] != value for key, value in expected.items()):
            raise ValueError(
                f"BKT parameters are immutable for {parameter_set['parameter_version']}/{skill_id}; "
                'create a new parameter_version instead'
            )
    return inserted


def seed_problem(connection, topic_id, source_group, public, private):
    problem_id, version = public['problem_id'], public['content_version']
    checksum = digest(private)
    old = connection.execute('SELECT topic_id,content_hash FROM problems WHERE problem_id=%s AND content_version=%s',
                             (problem_id, version)).fetchone()
    if old:
        if old['content_hash'] != checksum or old['topic_id'] != topic_id:
            raise ValueError(f'Content version is immutable: {problem_id}; create a new version')
        return False
    connection.execute('''INSERT INTO problems
        (problem_id,content_version,topic_id,family_id,source_group,primary_skill_id,review_status,public_payload,private_payload,content_hash)
        VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)''',
        (problem_id, version, topic_id, public['family_id'], source_group, public['primary_skill_id'],
         private['review']['status'], Jsonb(public), Jsonb(private), checksum))
    return True


def create_teacher(username, display_name, password):
    from app.accounts import create_account
    with connect() as connection:
        return str(create_account(connection, username=username.strip().lower(), display_name=display_name,
                                  role='teacher', password=password, must_change_password=False))


def read_password():
    import getpass
    import sys
    if not sys.stdin.isatty():
        return sys.stdin.readline().rstrip('\n')
    first, second = getpass.getpass('Mật khẩu: '), getpass.getpass('Nhập lại mật khẩu: ')
    if first != second:
        raise SystemExit('Hai lần nhập mật khẩu không khớp.')
    return first


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('command', choices=['migrate', 'seed', 'bootstrap', 'create-teacher'])
    parser.add_argument('--username')
    parser.add_argument('--name')
    args = parser.parse_args()
    if args.command == 'create-teacher':
        if not args.username or not args.name:
            raise SystemExit('Cần --username và --name.')
        password = read_password()
        if len(password) < 8:
            raise SystemExit('Mật khẩu cần ít nhất 8 ký tự.')
        from app.sessions import ApiError
        try:
            print(json.dumps({'teacher_account_id': create_teacher(args.username, args.name, password)}))
        except ApiError as error:
            raise SystemExit(error.message)
        raise SystemExit(0)
    result = {}
    if args.command in ('migrate', 'bootstrap'):
        with connect() as connection:
            result['migrations'] = migrate(connection)
    if args.command in ('seed', 'bootstrap'):
        with connect() as connection:
            result['seed'] = seed(connection)
            from app.member2_runtime import seed_member2, seed_team_expansion
            result['member2_seed'] = seed_member2(connection)
            result['team_expansion_seed'] = seed_team_expansion(connection)
            from app.db import demo_enabled
            if demo_enabled():
                from app.accounts import seed_demo_accounts
                result['demo_accounts'] = seed_demo_accounts(connection)
    if args.command == 'bootstrap':
        from app.kb_bootstrap import sync_runtime_snapshot
        result['kb_sync'] = sync_runtime_snapshot()
    print(json.dumps(result))
