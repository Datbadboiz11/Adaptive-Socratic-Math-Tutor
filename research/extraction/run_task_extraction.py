"""Chạy extraction dùng chung trên bộ bài viết lẫn chữ: so kết quả chấm khi có và không có extraction.

    python research/extraction/run_task_extraction.py                      # chỉ bộ chấm, không gọi API
    python research/extraction/run_task_extraction.py --llm openai --yes   # GỌI API THẬT, tốn phí

Mỗi ca chạy đúng đường của web: bộ chấm, rồi ``extraction_runtime.revalidate``. Ca nào bộ chấm đã đọc
được hết thì không gọi model. Kết quả thô ghi bằng ``--out`` vào ``data/`` (đã ignore).
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import statistics
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))
sys.path.insert(0, str(ROOT))
from app import extraction_runtime  # noqa: E402
from app.extraction.task_extractor import PROMPT_VERSION, TaskExtractor  # noqa: E402
from app.math_validator import validate  # noqa: E402
from app.member2_runtime import runtime_catalog  # noqa: E402
from research.llm_support import DEFAULT_MAX_CALLS, real_client  # noqa: E402

CASES_PATH = ROOT / "contracts" / "extraction" / "task-cases.live.v1.json"
OUTCOMES = ("graded_right", "asked_again", "graded_wrong")


def outcome(status: str, truth: str) -> str:
    """Kết quả chấm so với nhãn: chấm đúng, hỏi lại (không chấm), hoặc chấm sai."""
    if truth == "words":
        return "graded_right" if status not in {"verified_correct", "verified_incorrect"} else "graded_wrong"
    if status not in {"verified_correct", "verified_incorrect"}:
        return "asked_again"
    return "graded_right" if (status == "verified_correct") == (truth == "correct") else "graded_wrong"


def run(cases: list[dict], extractor: TaskExtractor | None) -> list[dict]:
    problems = {key[0]: item.private for key, item in runtime_catalog().items()}
    rows = []
    for case in cases:
        problem, lines = problems[case["problem_id"]], case["lines"]
        before = validate(problem, lines)
        after = before
        if extractor is not None:
            after = extraction_runtime.revalidate({"problem": problem, "steps": lines, "action": "submit"},
                                                  before, validate=validate, extractor=extractor)
        b, a = before["assessment"], after["assessment"]
        rows.append({**case, "before": b["assessment_status"], "after": a["assessment_status"],
                     "first_error_step": a.get("first_error_step"),
                     "before_outcome": outcome(b["assessment_status"], case["truth"]),
                     "after_outcome": outcome(a["assessment_status"], case["truth"]),
                     "extraction": after.get("extraction")})
    return rows


def report(rows: list[dict]) -> None:
    for set_ in dict.fromkeys(r["set"] for r in rows):
        part = [r for r in rows if r["set"] == set_]
        print(f"\n{set_} ({len(part)} ca)          không extraction   có extraction")
        for name in OUTCOMES:
            print(f"  {name:<22}{sum(r['before_outcome'] == name for r in part):>10}"
                  f"{sum(r['after_outcome'] == name for r in part):>16}")
    usages = [r["extraction"]["usage"] for r in rows if r["extraction"] and r["extraction"]["usage"]]
    if usages:
        latency = [u["latency_ms"] for u in usages]
        cost = sum(u["cost_usd"] or 0 for u in usages)
        print(f"\n{len(usages)} lần gọi ({PROMPT_VERSION}), latency trung vị {statistics.median(latency):.0f} ms, "
              f"lớn nhất {max(latency):.0f} ms, chi phí {cost:.5f} USD")
    for r in rows:
        if r["after_outcome"] == "graded_wrong":
            print(f"  chấm sai: {r['id']} {r['lines']} -> {r['after']}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--llm", choices=["none", "openai"], default="none")
    parser.add_argument("--max-calls", type=int, default=DEFAULT_MAX_CALLS)
    parser.add_argument("--yes", action="store_true", help="xác nhận gọi API thật")
    parser.add_argument("--out", type=Path, help="ghi từng ca ra JSONL, ví dụ data/extraction/task.jsonl")
    args = parser.parse_args(argv)
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8", errors="replace")
    cases = json.loads(CASES_PATH.read_text(encoding="utf-8"))["cases"]
    extractor = None
    if args.llm == "openai":
        client = real_client(len(cases), f"tối đa một lần cho mỗi ca trong {len(cases)} ca",
                             max_calls=args.max_calls, confirmed=args.yes)
        if client is None:
            return 2
        extractor = TaskExtractor(client)
    rows = run(cases, extractor)
    report(rows)
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8")
        print(f"\nĐã ghi {len(rows)} dòng vào {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
