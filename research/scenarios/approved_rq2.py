"""Bộ test RQ2: các ca mà quyết định đúng phụ thuộc KG hoặc BKT (``approved.rq2.v1.json``)."""
from __future__ import annotations

import argparse
from functools import lru_cache
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))
sys.path.insert(0, str(ROOT))

from research.scenarios import approved_dev as dev  # noqa: E402
from research.scenarios.approved_test import PARAMETERS, PROBLEMS, Q, leaks, session  # noqa: E402
from research.scenarios.contracts import ScenarioDataset, ScenarioDraft  # noqa: E402

OUT = ROOT / "contracts" / "scenarios" / "approved.rq2.v1.json"
DATASET_VERSION = "adaptive-approved-rq2-0.1.0"
LABELS = Path(__file__).with_name("labels") / "approved_rq2.final.json"
RAW_SHEET = True  # phiếu không đưa ước lượng BKT và kết luận sẵn sàng, để nhãn không dựa vào BKT
LADDER = [("minimal_hint", "prompt_self_check"), ("minimal_hint", "locate_error"), ("scaffold", "decompose_step")]


def _answer(concept: str, number: int) -> str:
    return dev.TEAM.problems[Q(concept, number)].reference_answer


def scenarios() -> list[ScenarioDraft]:
    out: list[ScenarioDraft] = []

    def add(s, title: str, tags: list[str]) -> None:
        out.append(s.scenario(title, tags, None, split="test"))

    n = iter(range(1, 100))

    def sid() -> str:
        return f"RQ2-{next(n):02d}"

    for concept, number in [("A04", 3), ("A06", 3), ("N04", 4), ("N05", 5), ("F08", 4), ("F09", 3), ("F03", 3),
                            ("N09", 4)]:
        add(session(sid(), Q(concept, number), {concept: "ĐĐ"}).work([_answer(concept, number)], "verified_correct"),
            f"{concept}: đúng lần thứ ba liên tiếp, có concept kế tiếp", ["ready_to_advance", "kg"])

    for concept, number, weak in [("A05", 3, "F01"), ("A03", 3, "A02"), ("A09", 3, "E02"), ("N10", 3, "A05"),
                                  ("E02", 5, "A01"), ("E01", 3, "F09")]:
        add(session(sid(), Q(concept, number), {concept: "ĐĐ", weak: "SS"})
            .work([_answer(concept, number)], "verified_correct"),
            f"{concept}: đủ điều kiện chuyển concept; {weak} (nền của một concept kế tiếp) đang yếu",
            ["ready_to_advance", "kg", "mastery_low"])

    for concept, number in [("A04", 4), ("A06", 4), ("N04", 5), ("N05", 6), ("F08", 3), ("F09", 4), ("F03", 4),
                            ("N09", 5)]:
        add(session(sid(), Q(concept, number), {concept: "SSSĐ"}).work([_answer(concept, number)], "verified_correct"),
            f"{concept}: đúng hai lần liên tiếp sau ba lần sai ở các phiên trước", ["not_ready", "mastery_low"])

    for concept, number, wrong, weak in [
            ("A05", 3, "x*x+81", "A04"), ("N07", 3, "49/150", "N04"), ("E07", 3, "x=-9", "E06"),
            ("F06", 5, "nghịch biến trên (-inf; 3), đồng biến trên (3; +inf)", "F05"),
            ("A09", 5, "x+2|x+3; {-3}", "A08"), ("N10", 5, "18", "N09"), ("F09", 5, "27", "F08"),
            ("F04", 3, "x=-4; positive:x>-4; negative:x<-4", "F03")]:
        s = session(sid(), Q(concept, number), {weak: "SSS"}).work([wrong], "verified_incorrect")
        for level, (action, intent) in enumerate(LADDER, 1):
            s.tutor(action, intent, level).work([wrong], "verified_incorrect")
        add(s, f"{concept}: vẫn sai ở mức hint 3; kỹ năng nền {weak} sai cả ba lần trước",
            ["high_support", "prerequisite_error", "kg", "mastery_low"])
    return sorted(out, key=lambda s: int(s.scenario_id[4:]))


@lru_cache(maxsize=1)
def dataset() -> ScenarioDataset:
    from research.scenarios.rater_labels import load_final
    final = load_final(DATASET_VERSION, LABELS)
    drafts = [d.model_copy(update={"labels": final[d.scenario_id]}) if d.scenario_id in final else d
              for d in scenarios()]
    return ScenarioDataset(dataset_version=DATASET_VERSION, parameters=PARAMETERS, problems=PROBLEMS,
                           scenarios=drafts)


def sensitivity() -> list[dict]:
    """Quyết định của Rule-policy trên mỗi ca dưới từng cấu hình bỏ thành phần."""
    from types import SimpleNamespace

    from app.agent.decision import ExperimentConfiguration as E
    from app.agent.graph import project_state
    from app.agent.rule_policy import compute_readiness, rule_policy
    from research.evaluation.run_ablation import project_context
    from research.scenarios.build import with_graph_context
    from research.scenarios.replay import replay

    data, rows = dataset(), []
    for draft in data.scenarios:
        state, _ = replay(draft, data, dev.KG)
        ctx = with_graph_context(draft, state.current.concept_id, dev.KG)
        row = {"scenario_id": draft.scenario_id}
        for config in (E.FULL, E.NO_KG, E.NO_BKT, E.HEURISTIC):
            s = project_state(state, SimpleNamespace(configuration=config))
            s = s.model_copy(update={"readiness": compute_readiness(s)})
            p = rule_policy(s, project_context(ctx, s, config))
            row[config.value] = f"{p.action.value}/{p.intent.value}" + (f" {p.target_skill_id}" if p.target_skill_id else "")
        rows.append(row)
    return rows


def main(argv: list[str] | None = None) -> int:
    from research.scenarios.pilot_dev import review_sheet

    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--sheet", type=Path)
    parser.add_argument("--sensitivity", action="store_true")
    args = parser.parse_args(argv)
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8", errors="replace")
    if found := leaks(dev.dataset(), dataset()):
        print("FAIL: dev and RQ2 share problem families:\n  " + "\n  ".join(found))
        return 1
    if args.sensitivity:
        for row in sensitivity():
            full = row["full"]
            marks = [k for k in ("no_kg", "no_bkt", "heuristic") if row[k] != full]
            print(f"{row['scenario_id']}  full={full}  " + "  ".join(f"{k}={row[k]}" for k in marks)
                  + ("" if marks else "  (không đổi)"))
        return 0
    if args.sheet:
        args.sheet.parent.mkdir(parents=True, exist_ok=True)
        args.sheet.write_bytes((review_sheet(True, dataset(), dev.KG, raw=RAW_SHEET) + "\n").encode("utf-8"))
        print(f"Wrote {args.sheet}")
        return 0
    content = (dataset().model_dump_json(indent=2) + "\n").encode("utf-8")
    if args.check:
        if not OUT.exists() or OUT.read_bytes() != content:
            print(f"FAIL: {OUT.relative_to(ROOT)} differs from its source; run it without --check")
            return 1
        print(f"PASS: {OUT.relative_to(ROOT)} matches its source ({len(dataset().scenarios)} scenarios)")
        return 0
    OUT.write_bytes(content)
    print(f"Wrote {OUT.relative_to(ROOT)} ({len(dataset().scenarios)} scenarios)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
