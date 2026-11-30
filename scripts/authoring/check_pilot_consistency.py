"""Dò lỗi lệch giữa đề hiển thị, dữ liệu chấm, lời giải mẫu và mẫu lỗi trong các file nháp pilot.

Bổ sung cho ``check_draft``: checker cũ chỉ chấm dữ liệu máy (expression, đáp án), không so với phần học
sinh nhìn thấy. Script này chỉ đọc, không sửa file. Các phép so khớp là heuristic: một cảnh báo cần người
xem lại, và một mục không bị cảnh báo chưa có nghĩa là đúng.

    python scripts/authoring/check_pilot_consistency.py            # cả ba file nháp
    python scripts/authoring/check_pilot_consistency.py --json      # in kết quả dạng JSON
"""
import argparse
import json
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))

SOURCES = {
    "Member 1": ROOT / "content/authoring/member1-original-pilot.v1.json",
    # Bản phát hành v2 đang chạy trên web = nháp v1 + sửa đổi và lời giải mẫu của lượt review v2.
    "Member 2": ROOT / "content/authoring/member2-original-pilot.v2.json",
    "Member 3": ROOT / "content/authoring/member3-original-pilot.v1.json",
}


def load_packs(path):
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    if "packs" in data:
        return data["packs"]
    sys.path.insert(0, str(ROOT / "scripts/authoring"))
    from prepare_member2_pilot import SOURCE, review_edition
    worked = data["worked_examples"]
    _, _, packs, _ = review_edition(json.loads(SOURCE.read_text(encoding="utf-8")), set(worked))
    for concept_id, spec in packs.items():
        for family, text in zip(spec["families"], worked[concept_id], strict=True):
            family["worked"] = text
    return packs
SUPERSCRIPT = str.maketrans("⁰¹²³⁴⁵⁶⁷⁸⁹⁻", "0123456789-")


def _sympy():
    import sympy as sp
    from sympy.parsing.sympy_parser import (
        convert_xor, implicit_multiplication_application, parse_expr, standard_transformations,
    )
    transformations = standard_transformations + (implicit_multiplication_application, convert_xor)
    return sp, lambda text: parse_expr(text, transformations=transformations, local_dict={"x": sp.Symbol("x"),
                                                                                         "y": sp.Symbol("y")})


def normalize(text):
    text = re.sub(r"[⁰¹²³⁴⁵⁶⁷⁸⁹⁻]+", lambda m: "^(" + m.group().translate(SUPERSCRIPT) + ")", text)
    text = (text.replace("−", "-").replace("–", "-").replace("·", "*").replace("×", "*")
            .replace("√", "sqrt").replace("≠", "!=").replace("½", "(1/2)").replace("⅓", "(1/3)")
            .replace("⅔", "(2/3)").replace("¼", "(1/4)").replace("¾", "(3/4)"))
    return text.strip()


def _side(text):
    """Một vế: ``a|b`` là phân thức a/b."""
    if "|" in text:
        numerator, denominator = text.split("|")
        return f"({numerator})/({denominator})"
    return text


def as_relations(text):
    """Đưa expression hoặc đề hiển thị về danh sách biểu thức (vế trái − vế phải); None nếu không đọc được."""
    sp, parse = _sympy()
    text = normalize(text)
    text = re.sub(r"\s+tại\s+.*$", "", text)  # "f(x)=2x−5 tại x=−4"
    text = re.sub(r"^\s*(?:sign)\s*;", "", text)
    if re.match(r"^\s*[a-z_]+\s*;", text):
        return None  # dữ liệu chấm có cấu trúc riêng (vd. "product; 3; -2; 5"), không phải biểu thức
    text = re.sub(r"^\s*(?:[fgh]\(x\)|y)\s*=", "", text)
    text = text.split(" @ ")[0]
    # "a/b : c/d" là chia hai phân số; dấu ":" còn lại là phép chia thường với thứ tự ưu tiên của nó.
    text = re.sub(r"(-?\d+/\d+)\s*:\s*(-?\(?-?\d+/\d+\)?)", r"(\1)/(\2)", text).replace(":", "/")
    if re.search(r"[a-wzA-Z]{2,}", text.replace("sqrt", "")):
        return None  # còn chữ (vd. "phương trình ..."): không tự so được
    parts = [part for part in re.split(r";", text) if part.strip()]
    if len(parts) == 2 and "|" in text and "=" not in text:
        parts = [f"{_side(parts[0])}={_side(parts[1])}"]  # rational_equation: "a|b; c|d"
    relations = []
    for part in parts:
        if any(token in part for token in ("!=", "<", ">", "{", "S=")):
            return None
        sides = part.split("=")
        if len(sides) > 2:
            return None
        try:
            values = [parse(_side(side.strip())) for side in sides]
        except Exception:
            return None
        # (biểu thức, có phải phương trình): chỉ phương trình f = 0 mới được đổi dấu cả hai vế.
        relations.append((values[0] - values[1], True) if len(values) == 2 else (values[0], False))
    return relations or None


def same_substitution(expression, display):
    """Bài tính giá trị: dữ liệu chấm "2*x-5 @ -4" phải khớp "tại x=−4" trong đề hiển thị."""
    stored = expression.split(" @ ")[1] if " @ " in expression else None
    match = re.search(r"tại\s*[a-z]\s*=\s*(.+?)\s*$", display)
    if stored is None and match is None:
        return True
    if stored is None or match is None:
        return False
    sp, parse = _sympy()
    try:
        return sp.simplify(parse(normalize(stored)) - parse(normalize(match.group(1)))) == 0
    except Exception:
        return False


def same_relations(left, right):
    sp, _ = _sympy()
    if len(left) != len(right):
        return False
    unmatched = list(right)
    for item, item_equation in left:
        for candidate in unmatched:
            value, equation = candidate
            # Dữ liệu chấm có thể lưu f thay cho phương trình f = 0 (vd. phương trình tích): khi một bên là
            # phương trình thì so như phương trình. Hai biểu thức tính giá trị thì phải giữ nguyên dấu.
            equation = equation or item_equation
            try:
                if sp.simplify(item - value) == 0 or (equation and sp.simplify(item + value) == 0):
                    unmatched.remove(candidate)
                    break
            except Exception:
                return False
        else:
            return False
    return True


TRIVIAL = {"0", "1"}


def numbers(text):
    """Các số nguyên viết thường (không tính số mũ viết nhỏ)."""
    return set(re.findall(r"\d+", text.replace("−", "-")))


def grade(kind, expression, answer, prompt=""):
    """Chấm một câu trả lời bằng đúng checker đáp án cuối; None nếu checker không đọc được."""
    from app.math_validator import validate_member2_answer
    problem = {"task": {"kind": kind, "expression": expression, "variable_value": None},
               "primary_skill_id": "SK-CHECK", "prompt": prompt, "review": {"status": "human_approved"}}
    if kind == "evaluate":
        problem["task"]["expression"], problem["task"]["variable_value"] = expression.split(" @ ")
    status = validate_member2_answer(problem, [answer])["assessment"]["assessment_status"]
    return {"verified_correct": True, "verified_incorrect": False}.get(status)


def check_pack(owner, concept_id, spec):
    findings, checked = [], {"display": 0, "worked": 0, "wrong": 0}

    def flag(kind, where, detail):
        findings.append({"owner": owner, "concept": concept_id, "check": kind, "where": where, "detail": detail})

    cases = []  # (vị trí, kind, expression, answer, display, prompt)
    for index, family in enumerate(spec["families"], 1):
        for number, seed in enumerate(family["problems"], 1):
            expression, answer, *display = seed
            cases.append((f"F{index}-P{number}", family["kind"], expression, answer, display[0] if display else "",
                          family["prompt"]))
        expression, answer, *display = family["example"]
        cases.append((f"F{index}-EX", family["kind"], expression, answer, display[0] if display else "",
                      family["prompt"]))

    for where, kind, expression, answer, display, prompt in cases:
        if "căn bậc hai" in prompt and "√" in display:
            flag("prompt", where, f"Đề lặp phép lấy căn: “{prompt.replace('{display}', display)}”")
        if not display or kind == "square_root":  # square_root lưu số dưới dấu căn, không lưu cả biểu thức
            continue
        machine, shown = as_relations(expression), as_relations(display)
        if machine is None or shown is None:
            continue
        checked["display"] += 1
        if not same_relations(machine, shown):
            flag("display", where, f"Đề hiển thị “{display}” khác dữ liệu chấm “{expression}”")
        elif not same_substitution(expression, display):
            flag("display", where, f"Giá trị thay vào trong đề “{display}” khác dữ liệu chấm “{expression}”")

    for index, family in enumerate(spec["families"], 1):
        expression, answer, *display = family["example"]
        shown = display[0] if display else expression
        result = numbers(answer) - TRIVIAL
        said = numbers(family.get("worked", "")) - TRIVIAL
        if result and said:  # lời giải chỉ mô tả cách làm, không có số, thì không so được
            checked["worked"] += 1
            # Lời giải mẫu của đúng ví dụ phải đi tới đáp án của ví dụ đó. Không số nào của đáp án xuất hiện
            # là dấu hiệu lời giải đang giải một bài khác.
            if not result & said and said - numbers(shown):
                flag("worked", f"F{index}-EX", f"Lời giải mẫu không đi tới đáp án “{answer}” của ví dụ “{shown}”: "
                                               f"“{family['worked']}”")

        target_where, kind, target_expression, target_answer, target_display, prompt = cases[(index - 1) * 3]
        wrong = family.get("wrong_steps", [family["wrong"]])[-1]
        known = numbers(target_expression) | numbers(target_display) | numbers(target_answer) | numbers(wrong)
        # Số tính ra (16, 36...) không có trong đề là bình thường. Chỉ cảnh báo số lạ trùng với số của một
        # bài khác cùng concept: dấu hiệu chép nhầm câu hỏi/mẫu lỗi từ bài khác.
        elsewhere = set().union(*(numbers(c[2]) | numbers(c[4]) for c in cases if c[0] != target_where))
        elsewhere -= TRIVIAL | {"2"}
        known |= {str(int(a) * int(b)) for a in known for b in known}
        for field in ("question", "hypothesis"):
            text = re.sub(r"\bM_[A-Z_]+\d+\b", "", family.get(field, ""))
            foreign = sorted((numbers(text) - known) & elsewhere)
            if foreign:
                flag("error_text", target_where, f"Câu {'hỏi chẩn đoán' if field == 'question' else 'giả thuyết lỗi'} "
                                                 f"nhắc số {', '.join(foreign)} không có trong bài “{target_display or target_expression}”: "
                                                 f"“{family[field]}”")
        if re.search(r"[*×:]", wrong):  # mẫu lỗi còn là phép tính: các số phải lấy từ đề
            foreign = (numbers(wrong) - numbers(target_expression) - numbers(target_display)) & elsewhere
            if len(foreign) * 2 > len(numbers(wrong) - TRIVIAL) and any(int(n) >= 10 for n in foreign):
                flag("wrong", target_where, f"Mẫu lỗi “{wrong}” dùng số {', '.join(sorted(foreign))} không có trong "
                                            f"bài “{target_display or target_expression}”")
        try:
            verdict = grade(kind, target_expression, wrong, prompt)
        except Exception:
            continue
        checked["wrong"] += 1
        if verdict is True:
            flag("wrong", target_where, f"Mẫu lỗi “{wrong}” lại được chấm đúng cho “{target_expression}”")
        elif kind == "numeric" and re.search(r"tối giản|rút gọn chưa hết|chưa rút gọn", family.get("hypothesis", "")):
            # Lỗi "chưa rút gọn hết" phải giữ nguyên giá trị phân số.
            try:
                from fractions import Fraction
                same = Fraction(wrong.replace("−", "-")) == Fraction(target_answer.replace("−", "-"))
            except (ValueError, ZeroDivisionError):
                same = True
            if not same:
                flag("wrong", target_where, f"Giả thuyết “chưa rút gọn hết” nhưng “{wrong}” khác giá trị đáp án "
                                            f"“{target_answer}”")
    return findings, checked


def run(sources=SOURCES):
    findings, totals = [], {"display": 0, "worked": 0, "wrong": 0}
    for owner, path in sources.items():
        packs = load_packs(path)
        for concept_id, spec in packs.items():
            found, checked = check_pack(owner, concept_id, spec)
            findings += found
            for key, value in checked.items():
                totals[key] += value
    return findings, totals


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--json", action="store_true", help="In kết quả dạng JSON")
    args = parser.parse_args()
    findings, totals = run()
    if args.json:
        print(json.dumps({"checked": totals, "findings": findings}, ensure_ascii=False, indent=2))
        return
    print(f"Đã so: {totals['display']} đề hiển thị, {totals['worked']} lời giải mẫu, {totals['wrong']} mẫu lỗi.")
    for item in findings:
        print(f"- [{item['owner']} · {item['concept']} · {item['where']}] {item['check']}: {item['detail']}")
    print(f"{len(findings)} cảnh báo cần người xem lại.")


if __name__ == "__main__":
    main()
