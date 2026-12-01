"""Render concept-level content and validator evidence for the reviewed team release."""
import argparse
from collections import Counter
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "backend")]

from app.kb_projection import load_example_publications, load_profile, load_source, project
from app.math_validator import validate
from app.member2_foundation import load_workboard
from app.member2_runtime import runtime_catalog

OUTPUT = ROOT / "docs/implementation/member2/team-readiness.md"
KB_MANIFEST = ROOT / "content/kb/team-approved-v1/manifest.json"


def render():
    registry, bank, origin = load_source("team-v1")
    projection = project(registry, bank, load_profile(), origin=origin,
                         examples=load_example_publications("team-v1"))
    projection.validate()
    manifest = json.loads(KB_MANIFEST.read_bytes())
    if projection.blocked or projection.snapshot_id != manifest["snapshot_id"]:
        raise ValueError("The approved KB manifest differs from the runtime source projection")

    assignments = {cid: a for a in load_workboard().assignments for cid in a.concept_ids}
    catalog = runtime_catalog()
    packs = {pack.concept_id: pack for pack in bank.packs}
    if (set(packs) != set(assignments) or len(packs) != len(bank.packs)
            or set(catalog) != {(case.case_id, pack.content_version) for pack in bank.packs for case in pack.problems}):
        raise ValueError("Approved packs and web catalog differ from the assigned curriculum")

    chunks = Counter((chunk.concept_id, chunk.kind) for chunk in projection.chunks)
    totals = Counter()
    rows, gaps = [], []
    browser_cases = {"A10", "F05", "N02", "E09"}
    for concept in sorted(registry.concepts, key=lambda c: c.concept_id):
        cid = concept.concept_id
        pack, assignment = packs[cid], assignments[cid]
        families = {case.family_id for case in pack.problems}
        kinds = sorted({case.task.kind for case in pack.problems})
        teaching = [chunks[cid, kind] for kind in ("explanation", "hint", "example")]
        if len(pack.problems) < 6 or len(families) < 3 or teaching != [1, 3, 3]:
            raise ValueError(f"Incomplete exercise or teaching coverage: {cid}")
        counts = Counter(problems=len(pack.problems), errors=len(pack.errors))
        for case in pack.problems:
            problem = catalog[case.case_id, pack.content_version].private
            for field, answer in (("đáp án", [case.reference_answer]), ("các bước", case.reference_steps)):
                assessment = validate(problem, answer)["assessment"]
                if assessment["assessment_status"] == "verified_correct":
                    counts[field] += 1
                else:
                    gaps.append(f"| {cid} | `{case.case_id}` | {field} | `{assessment['assessment_status']}` |")
        for error in pack.errors:
            problem = catalog[error.problem_id, pack.content_version].private
            assessment = validate(problem, error.response_steps)["assessment"]
            wrong = assessment["assessment_status"] == "verified_incorrect"
            first_step = assessment["first_error_step"]
            counts["wrong"] += wrong
            counts["localized"] += wrong and first_step == error.first_error_step
            if not wrong or first_step != error.first_error_step:
                actual = first_step if first_step is not None else "—"
                gaps.append(f"| {cid} | `{error.error_id}` | Bước sai {error.first_error_step} | "
                            f"`{assessment['assessment_status']}`, bước {actual} |")

        totals.update(counts)
        browser = "[26/11](part4/browser-stage4-2026-11-26.json)" if cid in browser_cases else "—"
        rows.append(f"| {cid} | {concept.title} | {assignment.owner[-1]} / {assignment.reviewer[-1]} | "
                    f"`{pack.content_version}` | {len(pack.problems)}/{len(families)}/{sum(teaching)} | "
                    f"{', '.join(f'`{kind}`' for kind in kinds)} | "
                    f"{counts['đáp án']}/{len(pack.problems)} · {counts['các bước']}/{len(pack.problems)} | "
                    f"{counts['wrong']}/{len(pack.errors)} · {counts['localized']}/{len(pack.errors)} | {browser} |")

    return "\n".join([
        "# Ma trận nghiệm thu danh mục 40 concept", "",
        "Sinh bằng `python scripts/checks/check_team_readiness.py --write`. Dùng `--check` để đối soát.", "",
        f"Snapshot nội dung đã duyệt `{projection.snapshot_id}`. "
        "Nguồn gồm [hồ sơ duyệt 27 pack](../../../content/authoring/batches/team-expansion.v1/reviews.json), "
        "[lô Member 2](../../../content/authoring/batches/member2-original.v2/manifest.json) "
        "và [manifest KB chung](../../../content/kb/team-approved-v1/manifest.json).", "",
        f"- **{len(packs)} concept, {totals['problems']} bài, {len(projection.chunks)} đoạn KB.** "
        "Mỗi concept có ít nhất 3 họ bài, một giải thích, ba gợi ý và ba ví dụ.",
        f"- Bộ chấm xác minh đúng {totals['đáp án']}/{totals['problems']} đáp án tham chiếu và "
        f"{totals['các bước']}/{totals['problems']} chuỗi bước lưu trong pack.",
        f"- Bộ chấm xác minh sai {totals['wrong']}/{totals['errors']} mẫu lỗi và xác định đúng "
        f"vị trí bước sai ở {totals['localized']}/{totals['errors']} mẫu. Đây là các ca từ pack biên soạn.",
        "- Cột browser dẫn tới ca đại diện đã lưu trên snapshot Chặng 4. "
        "Dấu — nghĩa là hồ sơ đó chưa có ca theo concept. Cần gắn một lượt browser mới với snapshot 40 concept.", "",
        "| ID | Concept | Soạn / review | Phiên bản pack | Bài/họ/KB | Dạng bài web | Đáp án · chuỗi bước | Sai · đúng vị trí | Browser |",
        "|---|---|---|---|---|---|---|---|---|", *rows, "",
        "## Ca cần đối chiếu với Member 1", "",
        "Đối chiếu cách ghi bước trong pack với grammar đầu vào và kết quả của bộ chấm. "
        "Chạy lại đúng ca sau khi chỉnh nội dung hoặc validator.", "",
        "| Concept | Ca | Kỳ vọng | Kết quả bộ chấm |", "|---|---|---|---|",
        *(gaps or ["| — | — | — | Tất cả ca đã khớp |"]), "",
    ])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    actions = parser.add_mutually_exclusive_group(required=True)
    actions.add_argument("--check", action="store_true")
    actions.add_argument("--write", action="store_true")
    options = parser.parse_args()
    data = render()
    if options.write:
        OUTPUT.write_bytes(data.encode("utf-8"))
    elif not OUTPUT.is_file() or OUTPUT.read_text(encoding="utf-8") != data:
        parser.exit(1, "Stale team readiness matrix. Run with --write to refresh it.\n")
    print("PASS: team readiness matrix matches the approved KB, web catalog, and validator")


if __name__ == "__main__":
    main()
