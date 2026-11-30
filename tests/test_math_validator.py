"""Reviewed-release g2-v1 grading across all 40 concepts."""
import json
from pathlib import Path
import sys

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'backend'))

from app.assessment_modes import ASSESSMENT_MODE
from app.math_validator import normalize, validate
from app.member2_runtime import all_demo_catalog
from app.agent.validator_analyzer import MISCONCEPTION_FAMILY
from app.misconceptions import CONCEPT_IDS, MISCONCEPTION_CATALOG


RELEASES = (
    'member1-original.v1',
    'member2-original.v2',
    'member3-original.v1',
)


@pytest.fixture(scope='module')
def private_by_problem():
    return {item.private['problem_id']: item.private for item in all_demo_catalog().values()}


@pytest.mark.parametrize('release', RELEASES)
def test_every_approved_reference_sequence_is_verified_by_g2(release, private_by_problem):
    path = ROOT / 'content' / 'authoring' / 'batches' / release / 'approved-bank.json'
    bank = json.loads(path.read_text(encoding='utf-8'))
    checked = 0
    for pack in bank['packs']:
        for problem in pack['problems']:
            result = validate(private_by_problem[problem['case_id']], problem['reference_steps'])['assessment']
            assert result['assessment_status'] == 'verified_correct', (problem['case_id'], result)
            assert result['validator_version'] == 'g2-v1'
            assert result['first_error_step'] is None
            checked += 1
    assert checked == len(bank['packs']) * 6


@pytest.mark.parametrize('release', RELEASES)
def test_approved_error_fixtures_report_first_wrong_step_and_diagnosis(release, private_by_problem):
    path = ROOT / 'content' / 'authoring' / 'batches' / release / 'approved-bank.json'
    bank = json.loads(path.read_text(encoding='utf-8'))
    for pack in bank['packs']:
        for fixture in pack['errors']:
            result = validate(private_by_problem[fixture['problem_id']], fixture['response_steps'])['assessment']
            assert result['assessment_status'] == 'verified_incorrect', (fixture['error_id'], result)
            assert result['first_error_step'] == fixture['first_error_step']
            assert result['misconception_candidate'] not in (None, '', 'unknown')
            assert result['diagnosis_status'] == 'suspected'
            assert result['validator_version'] == 'g2-v1'


def test_first_wrong_step_counts_the_copied_prompt_line():
    problem = {
        'assessment_mode': ASSESSMENT_MODE,
        'concept_id': 'E02',
        'primary_skill_id': 'SK-E02-SOLVE',
        'prompt': '7*x+9=44',
        'task': {'kind': 'linear_equation', 'expression': '7*x+9=44', 'variable_value': None},
        'review': {'status': 'human_approved'},
    }
    result = validate(problem, ['7*x+9=44', '7*x=35', 'x=6'])['assessment']
    assert result['assessment_status'] == 'verified_incorrect'
    assert result['first_error_step'] == 3
    assert result['evidence'] == ['step:3:not_equivalent']


def test_rational_intermediate_steps_keep_original_exclusions():
    problem = {
        'assessment_mode': ASSESSMENT_MODE,
        'concept_id': 'A09',
        'primary_skill_id': 'SK-A09-PRIMARY',
        'prompt': '(x*x-25)/(x+5)',
        'task': {'kind': 'rational_simplify', 'expression': 'x*x-25|x+5', 'variable_value': None},
        'review': {'status': 'human_approved'},
    }
    correct = validate(problem, ['(x*x-25)|(x+5);{-5}', 'x-5|1;{-5}'])['assessment']
    assert correct['assessment_status'] == 'verified_correct'
    missing_domain = validate(problem, ['x-5|1;{}'])['assessment']
    assert missing_domain['assessment_status'] == 'verified_incorrect'
    assert missing_domain['first_error_step'] == 1


def test_linear_inequality_accepts_equivalent_intermediate_steps():
    problem = {
        'assessment_mode': ASSESSMENT_MODE,
        'concept_id': 'E10',
        'primary_skill_id': 'SK-E10-PRIMARY',
        'prompt': '2*x-7<5',
        'task': {'kind': 'linear_inequality', 'expression': '2*x-7<5', 'variable_value': None},
        'review': {'status': 'human_approved'},
    }
    result = validate(problem, ['2*x-7<5', '2*x<12', 'x<6'])['assessment']
    assert result['assessment_status'] == 'verified_correct'


def test_ascii_dot_between_factors_is_accepted_as_multiplication():
    problem = {
        'assessment_mode': ASSESSMENT_MODE,
        'concept_id': 'A02',
        'primary_skill_id': 'SK-A02-DISTRIBUTE',
        'prompt': 'Bỏ ngoặc và khai triển −(4x − 9).',
        'task': {'kind': 'polynomial', 'expression': '-(4*x-9)', 'variable_value': None},
        'review': {'status': 'human_approved'},
    }
    correct = validate(problem, ['-4.x+9'])['assessment']
    assert correct['assessment_status'] == 'verified_correct'
    assert normalize('4.5*x') == '4.5*x'
    wrong = validate(problem, ['-4.x+36'])['assessment']
    assert wrong['assessment_status'] == 'verified_incorrect'
    decimal_problem = {
        **problem,
        'prompt': 'Khai triển 4.5(x + 2).',
        'task': {'kind': 'polynomial', 'expression': '4.5*(x+2)', 'variable_value': None},
    }
    decimal = validate(decimal_problem, ['4.5*x+9'])['assessment']
    assert decimal['assessment_status'] == 'verified_correct'


def test_g2_misconception_ids_and_skills_cover_the_40_concept_registry():
    registry = json.loads((ROOT / 'content' / 'curriculum' / 'registry.v2.json').read_text(encoding='utf-8'))
    registered_skills = {
        skill['skill_id'] for concept in registry['concepts'] for skill in concept.get('skills', [])
    }
    assert len(CONCEPT_IDS) == 40
    assert set(MISCONCEPTION_CATALOG) == CONCEPT_IDS
    assert {entry['error_id'] for entries in MISCONCEPTION_CATALOG.values() for entry in entries} == set(MISCONCEPTION_FAMILY)
    for family, skill_id in MISCONCEPTION_FAMILY.values():
        assert family
        assert skill_id is None or skill_id in registered_skills


def test_reviewed_release_evidence_uses_shared_eligibility_gate():
    from app.tutor import outcome_eligibility

    opportunity = {
        'target_skill_id': 'SK-E02-SOLVE', 'relation': 'initial', 'is_first_attempt': True,
        'assistance_level': 0, 'assistance_received': False,
    }
    assessment = {
        'assessment_status': 'verified_correct', 'primary_skill_id': 'SK-E02-SOLVE',
        'validator_version': 'g2-v1',
    }
    assert outcome_eligibility({'assessment_mode': ASSESSMENT_MODE}, assessment,
                               opportunity, False, False) == {
        'eligible': True, 'reason': 'first_independent_verified',
    }
    assert outcome_eligibility({'assessment_mode': ASSESSMENT_MODE},
                               {**assessment, 'validator_version': ASSESSMENT_MODE},
                               opportunity, False, False) == {
        'eligible': True, 'reason': 'first_independent_verified',
    }


@pytest.mark.parametrize(('expression', 'answer'), [
    ('(x+1)*(x+2)', 'x*x+3*x+2'),
    ('(x+y)*(x-y)', 'x*x-y*y'),
])
def test_legacy_expansion_checker_handles_quadratic_and_multivariate(expression, answer):
    problem = {'primary_skill_id': 'SK-A04-PRIMARY',
               'task': {'kind': 'polynomial', 'expression': expression}}
    result = validate(problem, [answer])['assessment']
    assert result['assessment_status'] == 'verified_correct'
