"""Nhập nhãn test của người gán độc lập, đo đồng thuận, hòa giải hoặc duyệt nhãn một người."""
from __future__ import annotations

import argparse
import json
from itertools import combinations
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))
sys.path.insert(0, str(ROOT))

from pydantic import Field  # noqa: E402

from app.agent.decision import Contract, DecisionIntent, Identifier, PedagogicalAction  # noqa: E402
from research.scenarios.contracts import RaterLabel, StrategyLabels  # noqa: E402

LABEL_DIR = Path(__file__).with_name("labels")
FINAL = LABEL_DIR / "approved_test.final.json"
SETS = {"test": "approved_test", "rq2": "approved_rq2"}
ADJUDICATOR = "adjudication"

FIELDS = {"Action chấp nhận được": "acceptable", "Action bị cấm": "forbidden",
          "Intent hoặc skill cần hướng tới (nếu cần)": "detail", "Lý do": "rationale",
          "Ghi chú hòa giải": "note"}
LABEL_LINES = tuple(f"- {name}:" for name in FIELDS)
CASE = re.compile(r"^## ((?:AT|RQ2)-\d+)\.")
FIELD = re.compile(r"^- \**(" + "|".join(re.escape(n) for n in FIELDS) + r")\**:\**\s*(.*)$")
VERSION = re.compile(r"^# .*:\s*(\S+)\s*$")
EMPTY = {"", "-", "—", "không", "không có", "khong", "none", "x"}
ACTIONS = {a.value for a in PedagogicalAction}
INTENTS = {i.value for i in DecisionIntent}


class RaterFile(Contract):
    dataset_version: Identifier
    rater: Identifier
    source_sheet: str
    labels: dict[Identifier, RaterLabel] = Field(min_length=1)


class FinalFile(Contract):
    dataset_version: Identifier
    labels: dict[Identifier, StrategyLabels]


def _tokens(value: str) -> list[str]:
    value = value.replace("*", "").replace("`", "").strip()
    if value.lower() in EMPTY:
        return []
    return [t for t in re.split(r"[,;\s]+", value) if t]


def parse_sheet(text: str) -> tuple[str, dict[str, dict[str, str]]]:
    """Trả phiên bản phiếu và các trường nhãn thô của từng ca."""
    lines = text.splitlines()
    match = VERSION.match(lines[0]) if lines else None
    if not match:
        raise ValueError("Dòng đầu của phiếu phải là tiêu đề '# ...: <phiên bản bộ test>'")
    cases: dict[str, dict[str, str]] = {}
    current, last = None, None
    for line in lines[1:]:
        if case := CASE.match(line):
            current, last = cases.setdefault(case.group(1), {}), None
        elif current is None:
            continue
        elif field := FIELD.match(line):
            last = FIELDS[field.group(1)]
            current[last] = field.group(2).strip()
        elif line.startswith(("- ", "#")) or not line.strip():
            last = None
        elif last:
            current[last] = f"{current[last]} {line.strip()}".strip()
    return match.group(1), cases


def to_label(raw: dict[str, str], skills: set[str]) -> dict | None:
    """None nếu ca còn để trống."""
    acceptable, forbidden, detail = (_tokens(raw.get(k, "")) for k in ("acceptable", "forbidden", "detail"))
    rationale = raw.get("rationale", "").strip()
    if not (acceptable or forbidden or detail or rationale):
        return None
    problems = []
    if not acceptable:
        problems.append("chưa có action chấp nhận được")
    if not rationale:
        problems.append("chưa có lý do")
    actions = {a.lower() for a in acceptable + forbidden}
    if unknown := sorted(actions - ACTIONS):
        problems.append(f"action không có trong danh sách: {', '.join(unknown)}")
    known_skills = {s.upper(): s for s in skills}
    intents, targets = [], []
    for token in detail:
        if token.lower() in INTENTS:
            intents.append(token.lower())
        elif token.upper() in known_skills:
            targets.append(known_skills[token.upper()])
        else:
            problems.append(f"không phải intent hay skill: {token}")
    if problems:
        raise ValueError("; ".join(problems))
    fields = {"acceptable_actions": list(dict.fromkeys(a.lower() for a in acceptable)),
              "forbidden_actions": list(dict.fromkeys(a.lower() for a in forbidden)),
              "acceptable_intents": list(dict.fromkeys(intents)),
              "acceptable_target_skill_ids": list(dict.fromkeys(targets)), "rationale": rationale}
    if note := raw.get("note", "").strip():
        fields["note"] = note
    return fields


def parse_review(text: str) -> tuple[str, dict[str, dict[str, str]]]:
    """Như parse_sheet, cho file JSON adaptive-scenario-review-1.0."""
    data = json.loads(text)
    if data.get("kind") == "ai_draft":
        raise ValueError(f"File do AI gán ({data.get('reviewer')}), không phải người gán độc lập")
    cases = {}
    for entry in data["entries"]:
        cases[entry["scenario_id"]] = {
            "acceptable": ", ".join(entry.get("acceptable_actions", [])),
            "forbidden": ", ".join(entry.get("forbidden_actions", [])),
            "detail": " ".join([*entry.get("acceptable_intents", []), *entry.get("acceptable_target_skill_ids", [])]),
            "rationale": entry.get("rationale", ""), "note": entry.get("correction", "")}
    return data["dataset_version"], cases


def read_labels(text: str, version: str, scenario_ids: set[str], skills: set[str]) -> tuple[dict[str, dict], list[str]]:
    sheet_version, cases = parse_review(text) if text.lstrip().startswith("{") else parse_sheet(text)
    if sheet_version != version:
        raise ValueError(f"Phiếu làm cho {sheet_version}, bộ test hiện là {version}: cần phiếu mới")
    errors, labels = [], {}
    if unknown := sorted(set(cases) - scenario_ids):
        errors.append(f"ca không có trong bộ test: {', '.join(unknown)}")
    for sid in sorted(set(cases) & scenario_ids):
        try:
            if (fields := to_label(cases[sid], skills)) is not None:
                labels[sid] = fields
        except ValueError as error:
            errors.append(f"{sid}: {error}")
    if errors:
        raise ValueError("Phiếu có lỗi:\n  " + "\n  ".join(errors))
    return labels, sorted(scenario_ids - set(labels))


def rater_label(rater: str, fields: dict) -> RaterLabel:
    return RaterLabel(rater=rater, **{k: v for k, v in fields.items() if k != "note"})


def import_rater(rater: str, sheet: Path, version: str, scenario_ids: set[str], skills: set[str],
                 out_dir: Path = LABEL_DIR, prefix: str = "approved_test") -> tuple[Path, list[str]]:
    if rater == "final":
        raise ValueError(f"Tên người gán '{rater}' trùng tên file nhãn chốt")
    labels, missing = read_labels(sheet.read_text(encoding="utf-8"), version, scenario_ids, skills)
    errors = []
    built = {}
    for sid, fields in labels.items():
        try:
            built[sid] = rater_label(rater, fields)
        except ValueError as error:
            errors.append(f"{sid}: {_first_error(error)}")
    if errors:
        raise ValueError("Phiếu có lỗi:\n  " + "\n  ".join(errors))
    if not built:
        raise ValueError("Phiếu chưa có ca nào được gán nhãn")
    record = RaterFile(dataset_version=version, rater=rater, source_sheet=sheet.name, labels=built)
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / f"{prefix}.{rater}.json"
    path.write_text(record.model_dump_json(indent=2) + "\n", encoding="utf-8", newline="\n")
    return path, missing


def _first_error(error: Exception) -> str:
    errors = getattr(error, "errors", None)
    return errors()[0]["msg"] if callable(errors) else str(error)


def load_raters(version: str, label_dir: Path = LABEL_DIR, prefix: str = "approved_test") -> dict[str, RaterFile]:
    raters = {}
    for path in sorted(label_dir.glob(f"{prefix}.*.json")):
        if path.name == f"{prefix}.final.json":
            continue
        record = RaterFile.model_validate_json(path.read_text(encoding="utf-8"))
        if record.dataset_version != version:
            raise ValueError(f"{path.name} là nhãn cho {record.dataset_version}, bộ test hiện là {version}")
        raters[record.rater] = record
    return raters


def _key(label: RaterLabel) -> tuple:
    return (frozenset(label.acceptable_actions), frozenset(label.forbidden_actions),
            frozenset(label.acceptable_intents), frozenset(label.acceptable_target_skill_ids))


def kappa(pairs: list[tuple[bool, bool]]) -> float | None:
    """Cohen's kappa; None khi không xác định."""
    n = len(pairs)
    if not n:
        return None
    observed = sum(a == b for a, b in pairs) / n
    p1, p2 = sum(a for a, _ in pairs) / n, sum(b for _, b in pairs) / n
    expected = p1 * p2 + (1 - p1) * (1 - p2)
    return None if expected == 1 else (observed - expected) / (1 - expected)


def agreement(raters: dict[str, RaterFile]) -> dict:
    if len(raters) < 2:
        raise ValueError(f"Cần nhãn của ít nhất hai người, mới có: {', '.join(raters) or 'chưa ai'}")
    shared = sorted(set.intersection(*(set(r.labels) for r in raters.values())))
    pairs = []
    for a, b in combinations(sorted(raters), 2):
        la, lb = raters[a].labels, raters[b].labels
        per_action = {}
        for action in PedagogicalAction:
            decisions = [(action in la[s].acceptable_actions, action in lb[s].acceptable_actions) for s in shared]
            per_action[action.value] = {"kappa": kappa(decisions), a: sum(x for x, _ in decisions),
                                        b: sum(y for _, y in decisions)}
        pooled = [(action in la[s].acceptable_actions, action in lb[s].acceptable_actions)
                  for s in shared for action in PedagogicalAction]
        conflicts = [s for s in shared if set(la[s].acceptable_actions) & set(lb[s].forbidden_actions)
                     or set(lb[s].acceptable_actions) & set(la[s].forbidden_actions)]
        pairs.append({"raters": [a, b], "shared": len(shared),
                      "same_acceptable": sum(set(la[s].acceptable_actions) == set(lb[s].acceptable_actions)
                                             for s in shared),
                      "identical": sum(_key(la[s]) == _key(lb[s]) for s in shared),
                      "kappa_pooled": kappa(pooled), "per_action": per_action, "conflicts": conflicts})
    disputed = [s for s in shared if len({_key(r.labels[s]) for r in raters.values()}) > 1]
    incomplete = sorted(set.union(*(set(r.labels) for r in raters.values())) - set(shared))
    return {"shared": shared, "pairs": pairs, "disputed": disputed, "incomplete": incomplete}


def _show(label: RaterLabel) -> str:
    detail = ", ".join([*label.acceptable_intents, *label.acceptable_target_skill_ids]) or "không"
    return (f"chấp nhận {', '.join(label.acceptable_actions)}; cấm {', '.join(label.forbidden_actions) or 'không có'}; "
            f"intent/skill {detail}; lý do: {label.rationale}")


def _differences(raters: dict[str, RaterFile], sid: str) -> str:
    labels = {name: r.labels[sid] for name, r in sorted(raters.items())}
    notes = []
    for action in PedagogicalAction:
        says = {name: "chấp nhận" if action in l.acceptable_actions else "cấm" if action in l.forbidden_actions
                else "bỏ trống" for name, l in labels.items()}
        if len(set(says.values())) > 1:
            notes.append(f"{action.value} (" + ", ".join(f"{n} {v}" for n, v in says.items()) + ")")
    if len({frozenset(l.acceptable_intents) | frozenset(l.acceptable_target_skill_ids) for l in labels.values()}) > 1:
        notes.append("intent/skill khác nhau")
    return "; ".join(notes)


def adjudication_sheet(raters: dict[str, RaterFile], disputed: list[str], blind_sheet: str, version: str) -> str:
    blocks = {}
    for block in blind_sheet.split("\n## ")[1:]:
        lines = [l for l in block.rstrip().splitlines() if not l.startswith(LABEL_LINES)]
        blocks[block.split(".", 1)[0]] = "## " + "\n".join(lines)
    out = [f"# Phiếu hòa giải nhãn: {version}", "",
           f"{len(disputed)} ca hai người gán khác nhau. Mỗi ca: đọc nhãn của từng người, thống nhất rồi điền nhãn chốt "
           "vào các dòng trống (cách viết như phiếu gán nhãn). Ca để trống thì chưa được chốt.", ""]
    for sid in disputed:
        out.append(blocks.get(sid, f"## {sid}."))
        out += [f"- Nhãn của {name}: {_show(r.labels[sid])}" for name, r in sorted(raters.items())]
        out += [f"- Khác nhau: {_differences(raters, sid)}", *[f"{line} " for line in LABEL_LINES], ""]
    return "\n".join(out)


def adjudicate(raters: dict[str, RaterFile], version: str, sheet_text: str | None, skills: set[str],
               by: str = ADJUDICATOR) -> tuple[FinalFile, list[str]]:
    """Ca đồng thuận chốt luôn, ca khác lấy từ phiếu hòa giải; trả kèm ca còn chờ."""
    result = agreement(raters)
    filled = {}
    if sheet_text is not None:
        filled, _ = read_labels(sheet_text, version, set(result["disputed"]), skills)
    final, errors = {}, []
    for sid in result["shared"]:
        independent = [raters[name].labels[sid] for name in sorted(raters)]
        if sid in filled:
            fields = dict(filled[sid])
            note = fields.pop("note", None)
        elif sid not in result["disputed"]:
            first = independent[0]
            fields = {"acceptable_actions": first.acceptable_actions, "forbidden_actions": first.forbidden_actions,
                      "acceptable_intents": first.acceptable_intents,
                      "acceptable_target_skill_ids": first.acceptable_target_skill_ids,
                      "rationale": " | ".join(f"{l.rater}: {l.rationale}" for l in independent)}
            note = "Các người gán độc lập cho nhãn giống hệt; không cần hòa giải."
        else:
            continue
        try:
            final[sid] = StrategyLabels(**fields, review_status="adjudicated", author=by,
                                        independent_labels=independent, adjudication_note=note)
        except ValueError as error:
            errors.append(f"{sid}: {_first_error(error)}")
    if errors:
        raise ValueError("Nhãn chốt có lỗi:\n  " + "\n  ".join(errors))
    pending = sorted(set(result["disputed"]) - set(final))
    return FinalFile(dataset_version=version, labels=final), pending


def approve(rater: RaterFile, version: str, corrected_text: str | None, skills: set[str],
            by: str) -> FinalFile:
    """Nhãn một người gán làm nhãn test, kèm bản sửa của người duyệt nếu có; giữ nhãn gốc."""
    if by == rater.rater:
        raise ValueError("Người duyệt phải khác người gán")
    fixed = {}
    if corrected_text is not None:
        fixed, _ = read_labels(corrected_text, version, set(rater.labels), skills)
    final, errors = {}, []
    for sid, original in sorted(rater.labels.items()):
        fields = dict(fixed[sid]) if sid in fixed else original.model_dump(exclude={"rater"})
        note = fields.pop("note", None)
        if note is None and _key(rater_label(rater.rater, fields)) != _key(original):
            errors.append(f"{sid}: nhãn bị sửa nhưng không có ghi chú sửa")
            continue
        try:
            final[sid] = StrategyLabels(**fields, review_status="human_approved", author=rater.rater, reviewer=by,
                                        independent_labels=[original], adjudication_note=note)
        except ValueError as error:
            errors.append(f"{sid}: {_first_error(error)}")
    if errors:
        raise ValueError("Nhãn duyệt có lỗi:\n  " + "\n  ".join(errors))
    return FinalFile(dataset_version=version, labels=final)


def load_final(version: str, path: Path = FINAL) -> dict[str, StrategyLabels]:
    if not path.exists():
        return {}
    record = FinalFile.model_validate_json(path.read_text(encoding="utf-8"))
    if record.dataset_version != version:
        raise ValueError(f"{path.name} là nhãn cho {record.dataset_version}, bộ test hiện là {version}: "
                         "cần gán nhãn và hòa giải lại các ca đã đổi")
    return record.labels


def _fmt(value: float | None) -> str:
    return "không xác định" if value is None else f"{round(value, 2) + 0.0:.2f}"  # + 0.0: không in -0.00


def report(result: dict) -> str:
    out = [f"Ca cả hai cùng gán: {len(result['shared'])}"]
    if result["incomplete"]:
        out.append(f"Ca mới có một người gán (chưa tính): {', '.join(result['incomplete'])}")
    for pair in result["pairs"]:
        a, b = pair["raters"]
        n = pair["shared"] or 1
        out += [f"\n{a} và {b}:",
                f"  Cùng tập action chấp nhận được: {pair['same_acceptable']}/{pair['shared']} "
                f"({pair['same_acceptable'] / n:.0%})",
                f"  Nhãn giống hệt (cả cấm, intent, skill): {pair['identical']}/{pair['shared']}",
                f"  Kappa gộp trên mọi action: {_fmt(pair['kappa_pooled'])}",
                f"  Xung đột (người này chấp nhận, người kia cấm): {len(pair['conflicts'])}"
                + (f" ({', '.join(pair['conflicts'])})" if pair["conflicts"] else ""),
                "  Theo action (kappa; số ca mỗi người chấp nhận):"]
        out += [f"    {action:<20} {_fmt(v['kappa']):>15}  {v[a]:>3} / {v[b]:<3}"
                for action, v in pair["per_action"].items()]
    out.append(f"\nCa cần hòa giải: {len(result['disputed'])}")
    return "\n".join(out)


def dev_kg():
    from research.scenarios.approved_dev import KG
    return KG


def _test_set(name: str = "test"):
    import importlib
    module = importlib.import_module(f"research.scenarios.{SETS[name]}")
    data = module.dataset()
    return module, data, {s.scenario_id for s in data.scenarios}, set(data.parameters)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--set", choices=sorted(SETS), default="test", help="bộ tình huống (mặc định: test)")
    sub = parser.add_subparsers(dest="command", required=True)
    one = sub.add_parser("import", help="nhập phiếu đã điền của một người gán")
    one.add_argument("rater", help="tên người gán, viết không dấu, ví dụ cuong")
    one.add_argument("sheet", type=Path)
    agree = sub.add_parser("agree", help="đo đồng thuận và ghi phiếu hòa giải")
    agree.add_argument("--sheet", type=Path, help="ghi phiếu hòa giải (Markdown) ra file này")
    final = sub.add_parser("adjudicate", help="ghi nhãn chốt từ ca đồng thuận và phiếu hòa giải đã điền")
    final.add_argument("sheet", type=Path, nargs="?", help="phiếu hòa giải đã điền; bỏ trống thì chỉ chốt ca đồng thuận")
    final.add_argument("--by", default=ADJUDICATOR, help="người chốt nhãn (mặc định: adjudication)")
    single = sub.add_parser("approve", help="dùng nhãn của một người gán, kèm bản sửa của người duyệt nếu có")
    single.add_argument("rater")
    single.add_argument("corrected", type=Path, nargs="?", help="bản sửa, dạng phiếu hoặc JSON")
    single.add_argument("--by", required=True, help="người duyệt, khác người gán")
    args = parser.parse_args(argv)
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8", errors="replace")
    module, data, ids, skills = _test_set(args.set)
    prefix = SETS[args.set]
    final_path = LABEL_DIR / f"{prefix}.final.json"
    version = data.dataset_version
    try:
        if args.command == "import":
            path, missing = import_rater(args.rater, args.sheet, version, ids, skills, prefix=prefix)
            print(f"Đã lưu {path.relative_to(ROOT)}: {len(ids) - len(missing)}/{len(ids)} ca có nhãn")
            if missing:
                print(f"Còn trống: {', '.join(missing)}")
        elif args.command == "agree":
            raters = load_raters(version, prefix=prefix)
            result = agreement(raters)
            print(report(result))
            if args.sheet:
                from research.scenarios.pilot_dev import review_sheet
                blind = review_sheet(True, data, dev_kg(), raw=getattr(module, "RAW_SHEET", False))
                args.sheet.parent.mkdir(parents=True, exist_ok=True)
                args.sheet.write_text(adjudication_sheet(raters, result["disputed"], blind, version) + "\n",
                                      encoding="utf-8", newline="\n")
                print(f"Đã ghi phiếu hòa giải {args.sheet}")
        else:
            if args.command == "approve":
                raters = load_raters(version, prefix=prefix)
                if args.rater not in raters:
                    raise ValueError(f"Chưa nhập nhãn của {args.rater}")
                text = args.corrected.read_text(encoding="utf-8") if args.corrected else None
                record, pending = approve(raters[args.rater], version, text, skills, args.by), []
            else:
                text = args.sheet.read_text(encoding="utf-8") if args.sheet else None
                record, pending = adjudicate(load_raters(version, prefix=prefix), version, text, skills, args.by)
            final_path.parent.mkdir(parents=True, exist_ok=True)
            final_path.write_text(record.model_dump_json(indent=2) + "\n", encoding="utf-8", newline="\n")
            print(f"Đã lưu {final_path.relative_to(ROOT)}: {len(record.labels)}/{len(ids)} ca có nhãn chốt")
            if pending:
                print(f"Còn chờ hòa giải: {', '.join(pending)}")
            print(f"Chạy lại `python -m {module.__name__}` để gắn nhãn vào file JSON của bộ này")
    except ValueError as error:
        print(f"FAIL: {error}")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
