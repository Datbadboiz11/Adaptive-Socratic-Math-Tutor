"""Deterministic eligibility and two-state BKT; the LLM cannot write these values."""
import json
import math
from pathlib import Path
from collections.abc import Mapping

PARAMETERS = json.loads((Path(__file__).resolve().parents[2] / 'content/bkt.bootstrap.v1.json').read_text(encoding='utf-8'))
VERSION = PARAMETERS['parameter_version']
VIETNAMESE_INIT_VERSION = 'vn-init-1.0.0'
PARAMETER_FIELDS = ('prior', 'learn', 'guess', 'slip', 'forget')


def _validated_parameter_row(values, version=None):
    if not isinstance(values, Mapping):
        raise ValueError('BKT parameter row must be an object')
    result = {key: values[key] for key in PARAMETER_FIELDS if key in values}
    if set(result) != set(PARAMETER_FIELDS):
        raise ValueError('BKT parameter row must define prior, learn, guess, slip and forget')
    for key, value in result.items():
        if (not isinstance(value, (int, float)) or isinstance(value, bool)
                or not math.isfinite(value) or not 0 <= value <= 1):
            raise ValueError(f'Invalid BKT probability: {key}')
    if result['guess'] >= 1 - result['slip']:
        raise ValueError('Guess must be less than one minus slip')
    row_version = version or values.get('parameter_version')
    if not isinstance(row_version, str) or not row_version:
        raise ValueError('BKT parameter_version is required')
    result['parameter_version'] = row_version
    if 'source' in values:
        result['source'] = values['source']
    if 'source_description' in values:
        result['source_description'] = values['source_description']
    if 'source_type' in values:
        result['source_type'] = values['source_type']
    if 'limitations' in values:
        result['limitations'] = values['limitations']
    if 'metadata' in values:
        result['metadata'] = values['metadata']
    return result


def load_parameter_set(path=None):
    """Load and validate a versioned BKT parameter file.

    A legacy single row is exposed as ``__default__``. A skill-specific file
    may use ``parameters_by_skill`` or ``skills`` with one row per skill.
    """
    source_path = Path(path) if path is not None else Path(__file__).resolve().parents[2] / 'content/bkt.bootstrap.v1.json'
    data = json.loads(source_path.read_text(encoding='utf-8'))
    if not isinstance(data, dict):
        raise ValueError('BKT parameter set must be a JSON object')
    version = data.get('parameter_version')
    if not isinstance(version, str) or not version:
        raise ValueError('BKT parameter_version is required')
    rows = data.get('parameters_by_skill', data.get('skills'))
    if rows is None:
        rows = {'__default__': data}
    elif isinstance(rows, list):
        # The Vietnamese initialization artifact stores reviewed source and
        # compatibility metadata alongside each skill row.
        indexed = {}
        for item in rows:
            if not isinstance(item, Mapping):
                raise ValueError('Every skill parameter entry must be an object')
            skill_id = item.get('vietnamese_skill_id', item.get('skill_id'))
            values = item.get('parameters')
            if not isinstance(skill_id, str) or not skill_id or not isinstance(values, Mapping):
                raise ValueError('Each skill parameter entry needs a skill_id and parameters object')
            if skill_id in indexed:
                raise ValueError(f'Duplicate skill_id in BKT parameter set: {skill_id}')
            indexed[skill_id] = {
                **values,
                'source_type': item.get('source'),
                'source_description': item.get('rationale') or data.get('source_mapping_version', ''),
                'metadata': {key: item.get(key) for key in (
                    'vietnamese_concept_id', 'source_parameter_basis', 'assistments_raw_skill',
                    'compatibility', 'rationale',
                )},
                'limitations': data.get('limitations', []),
            }
        rows = indexed
    if not isinstance(rows, dict) or not rows:
        raise ValueError('Expected a non-empty skill parameter map')
    result = {'parameter_version': version, 'source': data.get('source'), 'skills': {}}
    for skill_id, row in rows.items():
        if not isinstance(skill_id, str) or not skill_id:
            raise ValueError('Invalid skill_id in BKT parameter set')
        if not isinstance(row, Mapping):
            raise ValueError(f'BKT parameters for {skill_id} must be an object')
        row_version = row.get('parameter_version', version)
        if row_version != version:
            raise ValueError('A parameter set cannot mix parameter versions')
        merged = {**data, **row, 'parameter_version': version}
        result['skills'][skill_id] = _validated_parameter_row(merged, version=version)
    return result


def parameters_for(skill_id, parameter_set=None):
    """Return the validated skill row, falling back to ``__default__``/legacy parameters."""
    source = parameter_set if parameter_set is not None else load_parameter_set()
    if not isinstance(source, Mapping):
        raise ValueError('BKT parameter set must be a mapping')
    if 'skills' in source and isinstance(source['skills'], Mapping):
        rows = source['skills']
        version = source.get('parameter_version')
    elif 'parameters_by_skill' in source and isinstance(source['parameters_by_skill'], Mapping):
        rows = source['parameters_by_skill']
        version = source.get('parameter_version')
    else:
        rows = {'__default__': source}
        version = source.get('parameter_version')
    row = rows.get(skill_id, rows.get('__default__'))
    if row is None:
        row = PARAMETERS
        version = row.get('parameter_version')
    return _validated_parameter_row(row, version=version or row.get('parameter_version'))


def update(prior, correct, params=PARAMETERS):
    if not isinstance(correct, bool): raise ValueError('correct must be boolean')
    values = [prior, params['learn'], params['guess'], params['slip']]
    if 'prior' in params:
        values.append(params['prior'])
    if 'forget' in params:
        values.append(params['forget'])
    if any(not isinstance(v, (int, float)) or isinstance(v, bool)
           or not math.isfinite(v) or not 0 <= v <= 1 for v in values):
        raise ValueError('Invalid BKT probability')
    guess, slip, learn = params['guess'], params['slip'], params['learn']
    forget = params.get('forget', 0.0)
    if guess >= 1 - slip:
        raise ValueError('Guess must be less than one minus slip')
    prediction = prior*(1-slip)+(1-prior)*guess
    denominator = prediction if correct else 1-prediction
    if denominator <= 0: raise ValueError('Impossible observation under parameters')
    posterior = prior*((1-slip) if correct else slip)/denominator
    mastery_after = posterior * (1 - forget) + (1 - posterior) * learn
    return {'prediction_before':prediction,'mastery_before':prior,'mastery_after':mastery_after}


def eligibility(assessment, opportunity, observed=False, near=False, *, first_attempt=None,
                retry=False, request_id_seen=False, request_id=None, seen_request_ids=()):
    """Decide whether one verified, independent first attempt can update BKT.

    The request layer normally serves a committed request from its idempotency
    cache before reaching this function. The explicit retry/request ID inputs
    also make the no-double-count rule enforceable by other callers.
    """
    repeated_request = request_id_seen or retry or (
        request_id is not None and request_id in seen_request_ids
    ) or opportunity.get('request_id_seen', False)
    has_observation = observed or opportunity.get('has_standard_observation', False)
    assistance_level = opportunity.get('assistance_level', 0)
    relation = opportunity.get('relation', 'initial')
    if has_observation or repeated_request: reason='already_observed'
    elif opportunity.get('assistance_received', False) or assistance_level > 0 or opportunity.get('hint_used', False) or opportunity.get('hint_count', 0) > 0: reason='assisted'
    elif (first_attempt is False or opportunity.get('is_first_attempt') is False
          or opportunity.get('first_attempt') is False
          or opportunity.get('attempt_number', 1) > 1
          or opportunity.get('attempt_count', 1) > 1
          or relation == 'repeat'): reason='repeat'
    elif near or relation == 'near_practice': reason='near_practice'
    elif not isinstance(assessment, dict) or assessment.get('assessment_status') not in ('verified_correct','verified_incorrect'): reason='not_verified'
    elif assessment.get('primary_skill_id') != opportunity.get('target_skill_id'): reason='not_target_evidence'
    else: reason='first_independent_verified'
    return {'eligible':reason=='first_independent_verified','reason':reason}
