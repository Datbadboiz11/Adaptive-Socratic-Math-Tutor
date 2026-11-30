"""Fail early when a checkout lacks files needed to run the maintained release."""
import argparse
import hashlib
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
REQUIRED = (
    'README.md', 'compose.yaml',
    'content/curriculum/registry.v2.json',
    'content/curriculum/pilot.v2.json',
    'content/curriculum/member2-workboard-confirmation.v1.json',
    'content/curriculum/member2-stage1-update-confirmation.v1.json',
    'content/authoring/prompts/draft.v1.txt',
    'content/authoring/prompts/draft.v2.txt',
    'content/authoring/batches/member2-original.v2/manifest.json',
    'content/authoring/batches/member2-original.v2/approved-bank.json',
    'content/authoring/batches/member2-original.v2/registry-snapshot.json',
    'content/authoring/batches/member1-original.v1/manifest.json',
    'content/authoring/batches/member1-original.v1/approved-bank.json',
    'content/authoring/batches/member1-original.v1/registry-snapshot.json',
    'content/authoring/batches/member3-original.v1/manifest.json',
    'content/authoring/batches/member3-original.v1/approved-bank.json',
    'content/authoring/batches/member3-original.v1/registry-snapshot.json',
)


def _check_release(root, revision, concept_count, problem_count):
    directory = root / 'content/authoring/batches' / revision
    manifest = json.loads((directory / 'manifest.json').read_text(encoding='utf-8'))
    bank = json.loads((directory / 'approved-bank.json').read_text(encoding='utf-8'))
    registry = json.loads((directory / 'registry-snapshot.json').read_text(encoding='utf-8'))
    files = ('approved-bank.json', 'registry-snapshot.json')
    expected_hashes = {
        name: hashlib.sha256((directory / name).read_bytes()).hexdigest()
        for name in files
    }
    packs = bank.get('packs', [])
    concept_ids = {pack.get('concept_id') for pack in packs}
    if (manifest.get('basis') != 'user_confirmed_approval'
            or manifest.get('review_status') != 'human_approved'
            or manifest.get('files_sha256') != expected_hashes
            or manifest.get('content_version') != bank.get('content_version')
            or registry.get('content_version') != bank.get('content_version')
            or len(packs) != concept_count
            or len(concept_ids) != concept_count
            or len(manifest.get('packs', {})) != concept_count
            or concept_ids != set(manifest.get('packs', {}))
            or sum(len(pack.get('problems', [])) for pack in packs) != problem_count
            or any(len(pack.get('problems', [])) != 6 for pack in packs)):
        raise ValueError(f'{revision} approval, checksums, or {concept_count}-concept/{problem_count}-problem scope is invalid')

    record_ids = manifest.get('record_ids')
    if record_ids is None:
        record_ids = {concept_id: manifest.get('record_id') for concept_id in concept_ids}
    if set(record_ids) != concept_ids or any(not value for value in record_ids.values()):
        raise ValueError(f'{revision} is missing a review record ID for an approved concept')
    if revision == 'member3-original.v1' and len(set(record_ids.values())) != concept_count:
        raise ValueError('Member 3 release must preserve the 14 distinct approved review IDs')


def check(root):
    missing = [name for name in REQUIRED if not (root / name).is_file()]
    if missing:
        raise ValueError('Required release inputs are missing: ' + ', '.join(missing))
    retired = [path.relative_to(root).as_posix()
               for folder in ('content/authoring', 'research/retrieval/dev')
               for path in (root / folder).rglob('*') if path.is_file()
               and re.search(r'(^|/)(a02|e02)([./_-]|$)|/a02-e02', path.relative_to(root).as_posix(), re.I)]
    if retired:
        raise ValueError('Retired per-concept source files must not be published: ' + ', '.join(retired))
    for name in REQUIRED:
        if name.endswith('.json'):
            json.loads((root / name).read_text(encoding='utf-8'))
    compose = (root / 'compose.yaml').read_text(encoding='utf-8')
    if '\n  db:' not in compose or '\n  neo4j:' not in compose:
        raise ValueError('compose.yaml must retain the shared PostgreSQL and Neo4j services')
    registry = json.loads((root / 'content/curriculum/registry.v2.json').read_text(encoding='utf-8'))
    if len(registry['concepts']) != 40:
        raise ValueError('The release registry must retain all 40 concepts')
    _check_release(root, 'member1-original.v1', 13, 78)
    _check_release(root, 'member3-original.v1', 14, 84)
    return {'status': 'passed', 'required_files': len(REQUIRED), 'registry_concepts': 40,
            'released_demo_concepts': 27, 'released_demo_problems': 162,
            'shared_services': ['db', 'neo4j']}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, default=ROOT)
    args = parser.parse_args()
    try:
        print(json.dumps(check(args.root)))
    except (ValueError, OSError) as error:
        parser.exit(1, str(error) + '\n')


if __name__ == '__main__':
    main()
