"""Step-by-step verification for reviewed, authored math tasks.

The validator uses the bounded parser in ``math_validator`` for expressions,
equations and systems. Task-specific answer readers remain the authority for
the required final format; this module adds equivalent intermediate forms.
"""
from __future__ import annotations

import ast
from fractions import Fraction
import re


PROTOCOL_VERSION = 'g2-v1'
_SOLUTION_KINDS = frozenset({
    'linear_equation', 'word_equation', 'rational_equation', 'product_equation',
    'quadratic_roots', 'linear_elimination', 'linear_substitution',
    'linear_function_sign', 'exp_log_equation', 'quadratic_axis',
})


def _bounded_scalar(text: str):
    """Evaluate a small, variable-free arithmetic expression without eval()."""
    import sympy as sp

    source = text.strip().replace('−', '-').replace('×', '*').replace('·', '*').replace('÷', '/')
    source = source.replace('²', '^2').replace('^', '**')
    if not source or len(source) > 160:
        raise ValueError('Expected a bounded scalar')
    tree = ast.parse(source, mode='eval')
    if len(list(ast.walk(tree))) > 80:
        raise ValueError('Expression too complex')

    def visit(node, depth=0):
        if depth > 12:
            raise ValueError('Expression too deep')
        if isinstance(node, ast.Constant) and type(node.value) in (int, float):
            literal = ast.get_source_segment(source, node)
            if not re.fullmatch(r'\d{1,5}(?:\.\d{1,4})?', literal or ''):
                raise ValueError('Invalid numeric literal')
            return sp.Rational(literal)
        if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.UAdd, ast.USub)):
            value = visit(node.operand, depth + 1)
            return value if isinstance(node.op, ast.UAdd) else -value
        if isinstance(node, ast.BinOp):
            left, right = visit(node.left, depth + 1), visit(node.right, depth + 1)
            if isinstance(node.op, ast.Add):
                value = left + right
            elif isinstance(node.op, ast.Sub):
                value = left - right
            elif isinstance(node.op, ast.Mult):
                value = left * right
            elif isinstance(node.op, ast.Div) and right != 0:
                value = left / right
            elif isinstance(node.op, ast.Pow) and right.is_Integer and abs(int(right)) <= 12:
                value = left ** int(right)
            else:
                raise ValueError('Unsupported scalar operation')
            numerator, denominator = sp.fraction(value)
            if max(abs(int(numerator)).bit_length(), int(denominator).bit_length()) > 256:
                raise ValueError('Scalar exceeds the bounded scope')
            return value
        raise ValueError('Only numeric arithmetic is supported')

    return visit(tree.body)


def _answer_text(kind: str, text: str) -> str:
    from app.math_validator import normalize

    value = text.strip().translate(str.maketrans({
        '−': '-', '–': '-', '×': '*', '·': '*', '÷': '/', '²': '^2',
    }))
    if kind in ('polynomial', 'factored_polynomial', 'rational_operation', 'rational_simplify',
                'word_equation', 'special_factoring'):
        value = re.sub(r'x\s*\^\s*2|x\^2', 'x*x', value)
        value = re.sub(r'y\s*\^\s*2|y\^2', 'y*y', value)
        value = re.sub(r'(?<=[0-9)])\s*(?=[xy(])|(?<=[xy])\s*(?=\()', '*', value)
    return normalize(value)


def _operation_expression(expression: str) -> str | None:
    parts = [part.strip() for part in expression.split(';')]
    if len(parts) != 3:
        return None
    operation, left, right = parts
    op = {'+': '+', 'add': '+', '-': '-', 'subtract': '-', '*': '*', 'multiply': '*', '/': '/', 'divide': '/'}.get(operation)
    if op is None:
        return None

    def fraction(value):
        numerator, separator, denominator = value.partition('|')
        if not separator:
            raise ValueError('Rational operation operands need a numerator and denominator')
        return f'({numerator})/({denominator})'

    return f'{fraction(left)} {op} {fraction(right)}'


def _expression_text(task) -> str | None:
    kind, expression = task.kind, task.expression
    if kind == 'square_root':
        return f'sqrt({expression})'
    if kind == 'number_conversion':
        # The exact conversion reader handles decimal/percent literals; the
        # bounded symbolic parser intentionally does not parse a percent sign.
        return None
    if kind == 'rational_simplify':
        numerator, separator, denominator = expression.partition('|')
        return f'({numerator})/({denominator})' if separator else None
    if kind == 'rational_operation':
        return _operation_expression(expression)
    if kind in ('numeric', 'evaluate', 'polynomial', 'factored_polynomial', 'special_factoring',
                'quadratic_vertex', 'quadratic_axis', 'quadratic_monotonic'):
        return expression
    if kind in ('linear_function_sign',):
        return expression
    if kind == 'quadratic_sign':
        return expression.partition(';')[2].strip()
    if kind == 'slope_intercept':
        mode, separator, rest = expression.partition(';')
        return rest.strip() if separator and mode.strip() == 'linear' else None
    if kind == 'vieta':
        mode, separator, rest = expression.partition(';')
        return rest.strip() if separator and mode.strip() == 'sum_product' else None
    return None


def _equation_text(task) -> str | list[str] | None:
    kind, expression = task.kind, task.expression
    if kind in ('linear_equation', 'linear_substitution', 'linear_elimination'):
        return expression
    if kind == 'rational_equation':
        left, separator, right = expression.partition(';')
        if not separator:
            return None

        def fraction(value):
            numerator, bar, denominator = value.strip().partition('|')
            return f'({numerator})/({denominator})' if bar else value.strip()

        return f'{fraction(left)}={fraction(right)}'
    if kind == 'word_equation':
        fields = [part.strip() for part in expression.split(';')]
        if fields[0] == 'difference' and len(fields) == 4:
            _, gap, total, _unit = fields
            return f'x+(x+({gap}))={total}'
        if fields[0] == 'groups' and len(fields) == 5:
            _, groups, extra, total, _unit = fields
            return f'({groups})*x+({extra})={total}'
        if fields[0] == 'remaining' and len(fields) == 5:
            _, initial, removed_groups, remaining, _unit = fields
            return f'({initial})-({removed_groups})*x={remaining}'
    if kind == 'product_equation':
        return expression if '=' in expression else f'{expression}=0'
    if kind == 'quadratic_roots':
        return f'{expression}=0'
    if kind == 'linear_function_sign':
        return f'{expression}=0'
    if kind == 'quadratic_sign':
        return f'{expression.partition(";")[2].strip()}=0'
    if kind == 'vieta':
        fields = [part.strip() for part in expression.split(';')]
        if fields[0] == 'sum_product' and len(fields) == 2:
            return f'{fields[1]}=0'
        if fields[0] == 'from_sum_product' and len(fields) == 3:
            total, product = fields[1:]
            return f'x*x-({total})*x+({product})=0'
    return None


def _goal_state(problem, equation_text):
    if equation_text is None:
        return None
    from app.math_validator import prompt_state
    return prompt_state({'equations': equation_text, 'primary_skill_id': problem.get('primary_skill_id', '')})


def _expression_state(text, problem):
    from app.math_validator import parse_expression
    parsed = parse_expression(text)
    return {
        'kind': 'expression', 'expr': parsed.expr, 'exclusions': parsed.exclusions,
        'variables': parsed.variables, 'scope': str(problem.get('primary_skill_id', '')),
    }


def _parse_system(text, problem):
    from app.math_validator import prompt_state
    return prompt_state({'equations': text, 'primary_skill_id': problem.get('primary_skill_id', '')})


def _as_fraction(value):
    if isinstance(value, Fraction):
        return value
    try:
        if getattr(value, 'is_Rational', False):
            return Fraction(int(value.p), int(value.q))
    except (TypeError, ValueError, AttributeError):
        pass
    return None


def _component_matches(task, expected, text):
    """Validate a correctly calculated sub-result before the required final form."""
    kind = task.kind
    compact = re.sub(r'\s+', '', text).replace('−', '-').replace('≤', '<=').replace('≥', '>=')
    labels = {}
    if kind == 'slope_intercept' and isinstance(expected, tuple):
        labels = {'a': expected[0], 'b': expected[1]}
    elif kind == 'vieta':
        if expected[0] == 'sum_product':
            labels = {'s': expected[1], 'p': expected[2]}
        elif expected[0] == 'other_root':
            labels = {'x': expected[1]}
    elif kind == 'quadratic_roots' and isinstance(expected, tuple):
        labels = {'d': expected[0], 'delta': expected[0]}
        if compact.startswith('roots='):
            return _set_matches(compact[len('roots='):], expected[1])
    elif kind == 'quadratic_sign' and isinstance(expected, tuple):
        if compact.startswith('roots='):
            return _set_matches(compact[len('roots='):].split(';', 1)[0], frozenset(expected[0]))
        if compact.startswith('signs='):
            value = compact[len('signs='):].split(';', 1)[0]
            return tuple(value.split(',')) == tuple(expected[1])
        labels = {'x': None}
    elif kind == 'quadratic_vertex' and isinstance(expected, tuple):
        labels = {'x': expected[0], 'y': expected[1]}
    elif kind == 'quadratic_axis':
        labels = {'x': expected}
    elif kind in ('quadratic_monotonic', 'linear_function_sign'):
        if kind == 'quadratic_monotonic':
            boundaries = {item[2] for item in expected}
            labels = {'x': next(iter(boundaries)), 'h': next(iter(boundaries))}
        elif isinstance(expected, tuple):
            labels = {'x': expected[0]}
    elif kind == 'exponent_numeric' and isinstance(expected, tuple):
        power, domain = expected
        labels = {'a': power[0], 'b': power[1], 'v': power[2]}
        if compact.casefold() in ('r', 'ℝ'):
            return domain == 'R'
    elif kind == 'fraction_compare' and isinstance(expected, tuple):
        try:
            return _bounded_scalar(compact) in (expected[0], expected[2])
        except Exception:
            return False if re.fullmatch(r'[+-]?\d+(?:/\d+|\.\d+)?', compact) else None

    for part in re.split(r'[;,]', compact):
        match = re.fullmatch(r'([A-Za-z]+)=(.+)', part)
        if not match:
            continue
        name, value = match.groups()
        name = name.casefold()
        if name in labels:
            try:
                observed = _bounded_scalar(value)
            except Exception:
                return False
            target = labels[name]
            return target is not None and observed == target

    if kind == 'function_domain':
        expected_kind, boundary = expected
        condition = re.fullmatch(r'([xy])(!=|<=|>=|<|>)(.+)', compact)
        if condition:
            variable, operator, raw_value = condition.groups()
            try:
                value = _bounded_scalar(raw_value)
            except Exception:
                return False
            if expected_kind == 'exclude' and operator == '!=':
                return value in boundary
            if expected_kind == 'lower' and operator in ('>', '>='):
                return value == boundary
            if expected_kind == 'upper' and operator in ('<', '<='):
                return value == boundary

    if kind == 'exp_log_equation':
        match = re.fullmatch(r'(?:log|log_?\d+)?\(?([^=]+)\)?=(.+)', compact, flags=re.IGNORECASE)
        if match:
            left, right = match.groups()
            try:
                if left.casefold() in ('x', 's', 'p', 'd', 'delta'):
                    return _bounded_scalar(right) == expected
            except Exception:
                return False
    return None


def _set_matches(text, expected):
    value = text.strip()
    if value.startswith('{') and value.endswith('}'):
        parts = [part for part in re.split(r'[;,]', value[1:-1]) if part]
        try:
            return frozenset(_bounded_scalar(part) for part in parts) == frozenset(expected)
        except Exception:
            return False
    return None


def _inequality_matches(task, expected, text):
    if not re.search(r'<=|>=|<|>', text):
        return None
    try:
        from app.member3_math import inequality_solution
        value = inequality_solution(text)
    except Exception:
        return None
    if task.kind == 'linear_inequality':
        return value == expected
    if task.kind == 'function_domain':
        mode, boundary = expected
        operator, point = value
        if mode == 'lower' and operator in ('>', '>='):
            return point == boundary
        if mode == 'upper' and operator in ('<', '<='):
            return point == boundary
    return None


def _equation_matches(task, expected, goal_equation, text, problem):
    if '=' not in text:
        return None, None
    try:
        candidate = _parse_system(text, problem)
    except Exception:
        return None, None
    from app.math_validator import equivalent, _one_variable_signature
    if task.kind in ('product_equation', 'quadratic_roots', 'rational_equation'):
        try:
            roots = _one_variable_signature(candidate)[2]
            if roots[0] == 'finite':
                if task.kind == 'product_equation':
                    allowed = expected
                elif task.kind == 'quadratic_roots':
                    allowed = expected[1]
                else:
                    allowed = expected[1]
                from app.math_validator import _sp
                allowed_roots = frozenset(_sp().sympify(value) for value in allowed)
                return roots[1] <= allowed_roots, candidate
        except Exception:
            pass
    if task.kind in ('linear_elimination', 'linear_substitution') and isinstance(expected, tuple):
        try:
            from app.math_validator import _sp
            x, y = _sp().symbols('x y', real=True)
            point = {x: _sp().Rational(expected[0].numerator, expected[0].denominator),
                     y: _sp().Rational(expected[1].numerator, expected[1].denominator)}
            # A line or reduced system is an acceptable intermediate only if
            # the unique approved solution satisfies every submitted row.
            return all(_sp().simplify(row['expr'].subs(point)) == 0
                       for row in candidate.get('equations', ())), candidate
        except Exception:
            pass
    if goal_equation is not None:
        try:
            return equivalent(goal_equation, candidate), candidate
        except Exception:
            return False, candidate
    if task.kind == 'exp_log_equation' and candidate['kind'] == 'equations' and 'y' not in candidate['variables']:
        try:
            roots = _one_variable_signature(candidate)[2]
            return roots == ('finite', frozenset({_as_fraction(expected) or expected})), candidate
        except Exception:
            return False, candidate
    if task.kind in ('quadratic_vertex', 'quadratic_axis', 'quadratic_monotonic'):
        try:
            variable = next(iter(candidate['variables']), 'x')
            roots = _one_variable_signature(candidate)[2]
            target = expected[0] if task.kind == 'quadratic_vertex' else expected
            if task.kind == 'quadratic_monotonic':
                target = next(iter({item[2] for item in expected}))
            return roots == ('finite', frozenset({_as_fraction(target) or target})), candidate
        except Exception:
            return False, candidate
    return False, candidate


def _expression_matches(task, expected, goal_expression, text, problem):
    from app.math_validator import _domain_signature, _sp, equivalent
    pieces = text.split('=')
    try:
        candidates = [_expression_state(piece.strip().replace('|', '/'), problem) for piece in pieces]
    except Exception:
        return None, None
    if goal_expression is not None:
        try:
            matches = [equivalent(goal_expression, value) for value in candidates]
            return all(matches), candidates[-1]
        except Exception:
            return False, candidates[-1]
    scalar_target = _as_fraction(expected)
    if scalar_target is None and isinstance(expected, (int, float)):
        scalar_target = Fraction(str(expected))
    if scalar_target is not None:
        try:
            return all(not value['exclusions'] and _sp().cancel(value['expr'] - _sp().Rational(scalar_target.numerator, scalar_target.denominator)) == 0
                       for value in candidates), candidates[-1]
        except Exception:
            return False, candidates[-1]
    if task.kind == 'fraction_compare' and isinstance(expected, tuple):
        try:
            values = [_sp().cancel(value['expr']) for value in candidates]
            targets = [_sp().Rational(v.numerator, v.denominator) for v in (expected[0], expected[2])]
            return all(value in targets for value in values), candidates[-1]
        except Exception:
            return False, candidates[-1]
    if task.kind == 'quadratic_vertex' and isinstance(expected, tuple):
        try:
            targets = [_sp().Rational(_as_fraction(v).numerator, _as_fraction(v).denominator) for v in expected]
            return all(not value['variables'] and _sp().cancel(value['expr']) in targets for value in candidates), candidates[-1]
        except Exception:
            return False, candidates[-1]
    return None, candidates[-1]


def _rational_expression_matches(task, expected, text):
    """Check an intermediate rational form and retain every excluded value."""
    if task.kind not in ('rational_simplify', 'rational_operation') or not isinstance(expected, tuple):
        return None, None
    from app.authoring_extended_math import parse_set, rational_parts
    from app.math_validator import _sp
    try:
        fraction, separator, raw_domain = text.partition(';')
        numerator, bar, denominator = fraction.partition('|')
        if not bar:
            return None, None
        top, bottom, denominator_roots = rational_parts(f'{numerator}|{denominator}')
        exclusions = set(denominator_roots)
        if separator:
            domain = raw_domain.strip().replace(' ', '')
            exclusions.update(parse_set(domain))
        observed = _sp().cancel(top.as_expr() / bottom.as_expr())
        goal, goal_exclusions = expected
        exact_domain = frozenset(exclusions) == frozenset(goal_exclusions)
        same_value = _sp().cancel(observed - goal) == 0
        return bool(exact_domain and same_value), {
            'kind': 'rational_expression', 'expr': observed,
            'exclusions': frozenset(exclusions),
        }
    except Exception:
        return None, None


def _exponential_identity(task, expected, text):
    if task.kind == 'log_value':
        match = re.fullmatch(r'\s*([0-9./]+)\s*\^\s*([+-]?\d+)\s*=\s*([0-9./]+)\s*', text)
        if match:
            try:
                base, exponent, argument = _bounded_scalar(match[1]), int(match[2]), _bounded_scalar(match[3])
                from app.member3_math import _log
                return _log(base, argument) == Fraction(exponent) == expected
            except Exception:
                return False
    if task.kind == 'exp_log_equation':
        match = re.fullmatch(r'\s*([0-9./]+)\s*\^\s*\(?([^=]+)\)?\s*=\s*([0-9./]+)\s*', text)
        if match:
            try:
                base, exponent, argument = match.groups()
                from app.member3_math import exp_log_solution
                solved = exp_log_solution(f'exp;{base};{exponent};{argument}')
                return solved == expected
            except Exception:
                return False
    if task.kind == 'exponent_numeric':
        # A verified power identity is a valid intermediate step only when it
        # uses the power from this exercise; an unrelated true identity must
        # not pass the first step.
        match = re.fullmatch(r'\s*([0-9./]+)\s*\^\s*([+-]?\d+)\s*=\s*([0-9./]+)\s*', text)
        if match:
            try:
                base, power, value = expected[0]
                observed_base = _bounded_scalar(match[1])
                observed_power = int(match[2])
                observed_value = _bounded_scalar(match[3])
                return (observed_base == base and observed_power == power
                        and observed_base ** observed_power == observed_value == value)
            except Exception:
                return False
    return None


def _matches_goal(problem, task, expected, goal_expression, goal_equation, text):
    from app.authoring_math import response_value

    answer = _answer_text(task.kind, text)
    parsed = False
    try:
        observed = response_value(task, answer)
        parsed = True
        if observed == expected:
            return True, True, {'kind': 'answer', 'value': observed}
    except Exception:
        observed = None

    if not parsed:
        component = _component_matches(task, expected, text)
        if component is not None:
            return component, True, {'kind': 'component', 'value': text}

        rational, rational_state = _rational_expression_matches(task, expected, text)
        if rational is not None:
            return rational, True, rational_state

    exponential = _exponential_identity(task, expected, text)
    if exponential is not None:
        return exponential, True, {'kind': 'identity', 'value': text}

    inequality = _inequality_matches(task, expected, text)
    if inequality is not None:
        return inequality, True, {'kind': 'inequality', 'value': text}

    equation, equation_state = _equation_matches(task, expected, goal_equation, text, problem)
    if equation is not None:
        return equation, True, equation_state

    expression, expression_state = _expression_matches(task, expected, goal_expression, text, problem)
    if expression is not None:
        return expression, True, expression_state

    # A parseable, wrong final answer is a proven bad step even when it is not
    # written in a form that the general expression grammar understands.
    if parsed:
        return False, True, {'kind': 'answer', 'value': observed}
    try:
        scalar = _bounded_scalar(answer)
        numeric_expected = _as_fraction(expected)
        if numeric_expected is not None:
            return scalar == numeric_expected, True, {'kind': 'scalar', 'value': scalar}
    except Exception:
        pass
    return None, False, None


# Answer kinds whose final answer has no "=": a line "A = B" there means "A equals the answer".
_VALUE_KINDS = frozenset({
    'numeric', 'evaluate', 'polynomial', 'factored_polynomial', 'special_factoring', 'square_root',
    'log_value', 'number_conversion', 'function_domain', 'rational_simplify', 'rational_operation',
})
_PAIR_WITH_SEMICOLON = re.compile(r'\(\s*([^(),;]+?)\s*;\s*([^(),;]+?)\s*\)')
_TWO_SOLUTIONS = re.compile(r'^\s*x\s*(?:1|₁)?\s*=\s*([^=;,]+?)\s*(?:hoặc|hay|,|;)\s*x\s*(?:2|₂)?\s*=\s*([^=;,]+?)\s*$',
                            re.IGNORECASE)


def _rewrites(line: str) -> list[str]:
    """Other spellings of the same line, tried only when the line itself cannot be read."""
    compact = re.sub(r'\s*([=+\-*/<>;,(){}|!^∖\\])\s*', r'\1', line.strip())
    out = [compact,
           _PAIR_WITH_SEMICOLON.sub(r'(\1,\2)', compact),
           re.sub(r',(?=[A-Za-z]\w*=)', ';', compact)]
    if (two := _TWO_SOLUTIONS.match(line)):
        out.append('{' + two.group(1).strip() + ';' + two.group(2).strip() + '}')
    return [text for text in dict.fromkeys(out) if text != line]


def _chain(problem, task, expected, goal_expression, goal_equation, line):
    """Read "A = B = C" chains: equal numeric right sides collapse to "A = C"; in value tasks every side is the answer."""
    if any(mark in line for mark in '<>!;≠≤≥'):
        return None
    sides = [side.strip() for side in line.split('=')]
    if len(sides) < 2 or not all(sides):
        return None
    read = lambda text: _matches_goal(problem, task, expected, goal_expression, goal_equation, text)
    if len(sides) >= 3 and len({re.sub(r'\s+', '', side) for side in sides[1:]}) > 1:
        try:
            values = [_bounded_scalar(_answer_text(task.kind, side)) for side in sides[1:]]
        except Exception:
            values = None
        if values and all(value == values[0] for value in values):
            collapsed = f'{sides[0]}={sides[-1]}'
            matched, _, state = read(collapsed)
            if matched:
                return True, True, state, collapsed
    if task.kind not in _VALUE_KINDS:
        return None
    matched, _, state = read(sides[-1])
    if not matched or any(read(side)[0] is False for side in sides[:-1]):
        return None
    return True, True, state, sides[-1]


def _read_line(problem, task, expected, goal_expression, goal_equation, line):
    """``_matches_goal`` plus other spellings and "=" chains; also returns the text that was graded."""
    matched, recognized, state = _matches_goal(problem, task, expected, goal_expression, goal_equation, line)
    if matched:
        return matched, recognized, state, line
    for variant in _rewrites(line):
        again = _matches_goal(problem, task, expected, goal_expression, goal_equation, variant)
        if again[0] or (matched is None and again[0] is not None):
            (matched, recognized, state), line = again, variant
            break
    if not matched:
        chained = _chain(problem, task, expected, goal_expression, goal_equation, line)
        if chained is not None:
            return chained
    return matched, recognized, state, line


def _repeats_prompt(problem, task, line: str) -> bool:
    compact = lambda value: re.sub(r'\s+', '', str(value)).replace('−', '-')
    prompt = problem.get('prompt')
    if prompt and compact(line) == compact(prompt):
        return True
    return False


def _is_final_reviewed_form(task, text, prompt):
    from app.final_answer import is_final_form

    compact = lambda value: re.sub(r'\s+', '', _answer_text(task.kind, value))
    if task.kind != 'word_equation' and compact(text) == compact(task.expression):
        return False
    if not is_final_form(task.kind, task.expression, text, prompt):
        return False
    if task.kind == 'polynomial' and any(
            marker in prompt.casefold() for marker in ('khai triển', 'thu gọn', 'expanded')):
        from app.authoring_extended_math import check_expanded_quadratic
        try:
            check_expanded_quadratic(_answer_text(task.kind, text).replace('^2', '**2'))
        except (ValueError, SyntaxError, ZeroDivisionError):
            return False
    return True


def validate_reviewed_task(problem: dict, steps: list[str]) -> dict:
    """Verify all learner lines against the approved task's mathematical goal."""
    from app.assessment_modes import ASSESSMENT_MODE, TASK_KINDS
    from app.curriculum import DraftMathTask
    from app.math_validator import assessment
    from app.authoring_math import expected as expected_value, response_value

    normalization = [{'raw': raw, 'normalized': raw.strip()} for raw in steps]
    # Lines skipped as unreadable (1-based); extraction uses them to decide whether to run.
    unread = []
    result = {'assessment': assessment('unverified', 'cannot_verify'),
              'normalization': normalization, 'progress': 0, 'unread_lines': unread}

    def finish(status, reason, **fields):
        checked = assessment(status, reason)
        checked.update(validator_version=PROTOCOL_VERSION, **fields)
        result['assessment'] = checked
        return result

    if not isinstance(steps, (list, tuple)) or not steps or not any(str(line).strip() for line in steps):
        return finish('needs_clarification', 'ambiguous_input')
    if len(steps) > 12 or any(not isinstance(line, str) or len(line) > 160 for line in steps):
        return finish('unverified', 'cannot_verify')
    try:
        task = DraftMathTask.model_validate(problem.get('task'))
        if (task.kind not in TASK_KINDS or problem.get('review', {}).get('status') != 'human_approved'
                or problem.get('assessment_mode') != ASSESSMENT_MODE):
            return finish('unverified', 'unsupported_scope')
        expected = expected_value(task)
        expression_text = _expression_text(task)
        goal_expression = _expression_state(expression_text, problem) if expression_text else None
        equation_text = _equation_text(task)
        goal_equation = _goal_state(problem, equation_text)
        lines = list(steps)
        line_offset = 0
        if lines and _repeats_prompt(problem, task, lines[0]):
            lines = lines[1:]
            line_offset = 1
        if not lines:
            return finish('needs_clarification', 'ambiguous_input')

        from app.misconceptions import detect_misconception
        previous_text = equation_text if isinstance(equation_text, str) else task.expression
        previous_state = goal_equation or goal_expression
        verified_steps = 0
        graded = []
        for index, line in enumerate(lines, 1):
            matched, recognized, current_state, line = _read_line(
                problem, task, expected, goal_expression, goal_equation, line,
            )
            if matched is None:
                # Learners may include scratch labels or notes before the
                # mathematical answer. Ignore an unreadable line when a later
                # line can still be checked; an unreadable final line remains
                # a clarification request.
                unread.append(index + line_offset)
                if index < len(lines):
                    continue
                return finish('needs_clarification', 'ambiguous_input')
            if not matched:
                candidate = detect_misconception(
                    problem, step_index=index, before_text=previous_text,
                    after_text=line, previous_steps=lines[:index - 1],
                    before_state=previous_state,
                    after_state={'g2_goal_equivalent': False, 'candidate_state': current_state,
                                 'expected_value': expected},
                )
                fields = {
                    'primary_skill_id': problem.get('primary_skill_id'),
                    'first_error_step': index + line_offset,
                    'verification_method': 'symbolic_and_rule',
                    'evidence': [f'step:{index + line_offset}:not_equivalent'],
                    'error_family': candidate,
                    'misconception_candidate': candidate or 'unknown',
                    'diagnosis_status': 'suspected' if candidate else 'unverified',
                }
                reason = 'wrong_final_answer' if len(lines) == 1 else 'invalid_transformation'
                return finish('verified_incorrect', reason, **fields)
            verified_steps += 1
            graded.append(line)
            result['progress'] = verified_steps
            previous_text, previous_state = line, current_state or previous_state

        for last in [graded[-1], *_rewrites(graded[-1])]:
            try:
                final_value = response_value(task, _answer_text(task.kind, last))
            except Exception:
                final_value = None
            if (final_value == expected
                    and _is_final_reviewed_form(task, last, problem.get('prompt', ''))):
                return finish('verified_correct', 'valid_solution',
                              primary_skill_id=problem.get('primary_skill_id'),
                              verification_method='symbolic_and_rule',
                              evidence=['task:all_steps_equivalent', 'task:final_form'])
        return finish('unverified', 'valid_partial', verification_method='symbolic_and_rule',
                      evidence=['task:all_steps_equivalent_but_final_form_incomplete'])
    except (ValueError, SyntaxError, ZeroDivisionError, OverflowError, TypeError):
        return finish('unverified', 'unsupported_scope')
    except Exception:
        return finish('unverified', 'cannot_verify')
