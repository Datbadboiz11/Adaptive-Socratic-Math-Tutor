"""Build/check the complete, reviewed 40-concept teaching corpus without a database."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))

from app.authoring_math import audit_case
from app.final_answer import is_final_form
from app.kb_projection import load_profile, project
from app.member2_foundation import load_workboard
from app.team_curriculum import team_source

OUTPUT = ROOT / "content/kb/team-v1"
COMPLETION_SOURCE = ROOT / "content/authoring/team-kb-completion.v1.json"
COMPLETION_ORIGIN = "content/authoring/team-kb-completion.v1.json"
COMPLETION_OUTPUT = ROOT / "content/kb/team-completion-v1"
APPROVED_OUTPUT = ROOT / "content/kb/team-approved-v1"
PER_CONCEPT = Counter(explanation=1, hint=3, example=3)
TOTALS = Counter(explanation=40, hint=120, example=120)


def json_bytes(value):
    return (json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2) + "\n").encode("utf-8")


def audit_corpus(projection, bank):
    """Require every assigned concept, progressive hints and reviewed worked examples."""
    projection.validate()
    owners = {cid: row.owner for row in load_workboard().assignments for cid in row.concept_ids}
    packs = {pack.concept_id: pack for pack in bank.packs}
    if len(bank.packs) != 40 or set(packs) != set(owners) or projection.blocked:
        raise ValueError("The team corpus requires 40 reviewed packs and no blocked content")
    if Counter(chunk.kind for chunk in projection.chunks) != TOTALS:
        raise ValueError("Expected 40 explanations, 120 hints and 120 worked examples")
    rows = []
    for concept in projection.registry.concepts:
        cid = concept.concept_id
        chunks = [chunk for chunk in projection.chunks if chunk.concept_id == cid]
        counts = Counter(chunk.kind for chunk in chunks)
        if counts != PER_CONCEPT:
            raise ValueError(f"Incomplete teaching coverage: {cid}")
        hints = sorted((chunk for chunk in chunks if chunk.kind == "hint"), key=lambda c: c.hint_level)
        if [(hint.hint_level, hint.disclosure) for hint in hints] != [
                (1, "conceptual"), (2, "strategy"), (3, "scaffold")]:
            raise ValueError(f"Expected three progressive hint levels: {cid}")
        if any(chunk.review.status != "human_approved" or "\ufffd" in chunk.text for chunk in chunks):
            raise ValueError(f"Unreviewed or damaged teaching text: {cid}")
        examples = {chunk.problem_id: chunk for chunk in chunks if chunk.kind == "example"}
        pack = packs[cid]
        if set(examples) != {example.case_id for example in pack.examples}:
            raise ValueError(f"Example publication coverage differs from its source pack: {cid}")
        for example in pack.examples:
            audit_case(example)
            if not is_final_form(example.task.kind, example.task.expression, example.reference_answer):
                raise ValueError(f"Example answer is not in final form: {example.case_id}")
            # Publication prose is copied from approved materials, never reconstructed
            # from the private checker answer/steps. Every example has prompt + solution.
            prompt, separator, worked = examples[example.case_id].text.partition("\n\n")
            if not separator or not prompt.strip() or not worked.strip():
                raise ValueError(f"Missing example prompt or worked solution: {example.case_id}")
        rows.append({"concept_id": cid, "title": concept.title, "owner": owners[cid],
                     "counts": dict(counts), "chunk_count": len(chunks),
                     "content_ids": [chunk.content_id for chunk in chunks]})
    return rows


def complete_examples(projection, bank):
    """Build an editorial preview; new prose must never inherit old human approval."""
    specification = json.loads(COMPLETION_SOURCE.read_bytes())
    if specification["status"] != "draft" or specification["base_snapshot_id"] != projection.snapshot_id:
        raise ValueError("Completion draft must target the exact approved base snapshot")
    cases = {example.case_id: example for pack in bank.packs for example in pack.examples}
    amendments = {item["case_id"]: item for item in specification["examples"]}
    if len(amendments) != 8 or len(specification["examples"]) != 8 or not set(amendments).issubset(cases):
        raise ValueError("Expected eight distinct, known example completions")
    chunks = []
    for chunk in projection.chunks:
        data = chunk.model_dump(mode="json")
        item = amendments.get(chunk.content_id)
        if item:
            case = cases[chunk.content_id].model_copy(deep=True)
            case.reference_answer = item["answer"]
            case.reference_steps = [item["answer"]]
            audit_case(case)
            if not is_final_form(case.task.kind, case.task.expression, item["answer"]):
                raise ValueError(f"Completion answer is not in final form: {chunk.content_id}")
            prompt = chunk.text.partition("\n\n")[0]
            if not item["worked"].strip():
                raise ValueError(f"Missing completed solution: {chunk.content_id}")
            data.update(text=prompt + "\n\n" + item["worked"], content_version=specification["content_version"],
                        review={"status": "machine_checked", "author": specification["author"],
                                "source": "Lời giải bổ sung, chưa được con người duyệt",
                                "human_reviewer": None, "reviewed_at": None})
            data["provenance"]["origin"] = COMPLETION_ORIGIN
            data["source"].update(title="Lời giải bổ sung chờ duyệt",
                                  locator=COMPLETION_ORIGIN + "#" + chunk.content_id)
        # Deliberately a review document, not a KBChunk: that runtime contract
        # rejects unreviewed teaching prose. Never weaken it for an editorial preview.
        chunks.append(data)
    return chunks


def render_knowledge(projection, rows, *, completed_chunks=None):
    completion = completed_chunks is not None
    preview = {chunk["content_id"]: chunk for chunk in completed_chunks or []}
    lines = ["# Kho 280 đoạn kiến thức cho 40 concept", "",
             "40 giải thích, 120 gợi ý và 120 ví dụ có lời giải, từ nội dung đã duyệt của cả ba thành viên.", "",
             "Mỗi concept có 1 giải thích, 3 gợi ý tăng dần mức hỗ trợ và 3 ví dụ có lời giải.", "",
             "Bản đọc này được tạo từ cùng projection dùng để đồng bộ RAG. "
             "Metadata nguồn, phiên bản, hồ sơ duyệt và bộ lọc ví dụ được giữ trong `chunks.json`.", "",
             f"Snapshot nội dung: `{projection.snapshot_id}`. "
             "Đây là bản xuất nội dung; trạng thái kích hoạt và rút duyệt phải kiểm tra trên môi trường phục vụ.", "",
             "## Danh mục", "", "| Concept | Chủ đề | Phụ trách nội dung | Số đoạn |",
             "|---|---|---|---:|"]
    if completion:
        lines[0] = "# Bản hoàn thiện 280 đoạn kiến thức — chờ duyệt 8 lời giải bổ sung"
        lines[2] = "40 giải thích, 120 gợi ý và 120 ví dụ có lời giải; đã bổ sung các bước và kết luận cho 8 ví dụ."
        lines[6] = ("272 đoạn giữ nguyên nội dung đã duyệt. 8 lời giải mới được kiểm tra đáp án bằng máy, "
                    "chưa được con người duyệt và chưa thay thế bản đang phục vụ trong RAG. "
                    "Các mục này có nhãn ngay dưới mã ví dụ. `chunks.json` là bản xem trước để duyệt.")
        lines[8] = f"Snapshot nguồn đã duyệt: `{projection.snapshot_id}`. Bản xem trước không có quyền xuất bản runtime."
    for row in rows:
        lines.append(f"| {row['concept_id']} | {row['title']} | {row['owner']} | 7 |")
    for row in rows:
        cid = row["concept_id"]
        chunks = [chunk for chunk in projection.chunks if chunk.concept_id == cid]
        explanation = next(chunk for chunk in chunks if chunk.kind == "explanation")
        lines += ["", f"## {cid} — {row['title']}", "", f"Phụ trách nội dung: {row['owner']}.", "",
                  "### Giải thích", "", f"Mã: `{explanation.content_id}`", "", explanation.text, "",
                  "### Gợi ý"]
        for hint in sorted((c for c in chunks if c.kind == "hint"), key=lambda c: c.hint_level):
            lines += ["", f"**Mức {hint.hint_level}** — `{hint.content_id}`", "", hint.text]
        lines += ["", "### Ví dụ có lời giải"]
        for number, example in enumerate((c for c in chunks if c.kind == "example"), 1):
            data = preview.get(example.content_id, example.model_dump(mode="json"))
            prompt, _, worked = data["text"].partition("\n\n")
            lines += ["", f"#### Ví dụ {number}", "", f"Mã: `{example.content_id}`", ""]
            if data["review"]["status"] != "human_approved":
                lines += ["**Trạng thái: lời giải bổ sung đã kiểm tra đáp án bằng máy, chờ người duyệt.**", ""]
            lines += ["**Đề bài**", "", prompt, "", "**Lời giải**", "", worked]
    return ("\n".join(lines) + "\n").encode("utf-8")


def assets(*, completion=False, approved=False):
    if completion and approved:
        raise ValueError("Select either the historical preview or the approved completion")
    registry, bank, origin, examples = team_source(include_completions=approved)
    projection = project(registry, bank, load_profile(), origin=origin, examples=examples)
    rows = audit_corpus(projection, bank)
    chunks = complete_examples(projection, bank) if completion else [chunk.model_dump(mode="json") for chunk in projection.chunks]
    files = {
        "chunks.json": json_bytes(chunks),
        "knowledge.md": render_knowledge(projection, rows, completed_chunks=chunks if completion else None),
    }
    by_owner = {}
    for row in rows:
        totals = by_owner.setdefault(row["owner"], {"concept_count": 0, "chunk_count": 0,
                                                   "counts": dict.fromkeys(TOTALS, 0)})
        totals["concept_count"] += 1
        totals["chunk_count"] += row["chunk_count"]
        for kind, count in row["counts"].items():
            totals["counts"][kind] += count
    sources = ["content/authoring/batches/member2-original.v2/manifest.json",
               "content/authoring/batches/member2-original.v2/approved-bank.json",
               "content/authoring/batches/member2-original.v2/registry-snapshot.json",
               "content/kb/member2-v2/example-publications.json", "content/kb/member2-v2/manifest.json",
               "content/authoring/batches/team-expansion.v1/intake.json",
               "content/authoring/batches/team-expansion.v1/reviews.json",
               "content/curriculum/member2-workboard.v1.json", "content/kb/embedding-profile.v1.json"]
    manifest = {
        "schema_version": "1.0.0", "source": "team-v1", "snapshot_id": projection.snapshot_id,
        "registry_version": registry.content_version, "profile_id": projection.profile.profile_id,
        "concept_count": len(rows), "chunk_count": len(projection.chunks), "counts": dict(TOTALS),
        "blocked": list(projection.blocked), "by_owner": by_owner, "concepts": rows,
        "checks": {"example_reference_math": 120, "example_final_form": 120,
                   "example_prompt_and_worked_solution": 120, "progressive_hint_sets": 40},
        "usage": "archival_export_not_runtime_authorization",
        "source_file_sha256": {name: hashlib.sha256((ROOT / name).read_bytes()).hexdigest() for name in sources},
        "files_sha256": {name: hashlib.sha256(content).hexdigest() for name, content in files.items()},
    }
    if completion:
        manifest["base_snapshot_id"] = manifest.pop("snapshot_id")
        manifest["usage"] = "editorial_preview_not_runtime_authorization"
        manifest["review_status"] = "pending_human_review_of_8_completed_examples"
        manifest["pending_review_content_ids"] = [chunk["content_id"] for chunk in chunks
                                                   if chunk["review"]["status"] != "human_approved"]
        manifest["review_counts"] = dict(Counter(chunk["review"]["status"] for chunk in chunks))
        manifest["checks"]["completion_reference_math"] = 8
        manifest["source_file_sha256"][COMPLETION_SOURCE.relative_to(ROOT).as_posix()] = hashlib.sha256(
            COMPLETION_SOURCE.read_bytes()).hexdigest()
    if approved:
        from app.team_completion import APPROVAL_PATH

        approval = json.loads(APPROVAL_PATH.read_bytes())
        manifest["review_status"] = "human_approved"
        manifest["approved_example_completion_count"] = 8
        manifest["approval_record"] = APPROVAL_PATH.relative_to(ROOT).as_posix()
        manifest["review_counts"] = dict(Counter(chunk["review"]["status"] for chunk in chunks))
        manifest["source_file_sha256"].update(approval["source_file_sha256"])
        manifest["source_file_sha256"][APPROVAL_PATH.relative_to(ROOT).as_posix()] = hashlib.sha256(
            APPROVAL_PATH.read_bytes()).hexdigest()
    files["manifest.json"] = json_bytes(manifest)
    return files


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="Verify exported bytes against the current approved sources")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--completion", action="store_true", help="Build/check the historical editorial preview")
    mode.add_argument("--approved", action="store_true", help="Build/check the currently approved 280-chunk release")
    args = parser.parse_args()
    prepared = assets(completion=args.completion, approved=args.approved)
    output = APPROVED_OUTPUT if args.approved else COMPLETION_OUTPUT if args.completion else OUTPUT
    if args.check:
        for name, content in prepared.items():
            path = output / name
            if not path.is_file() or path.read_bytes() != content:
                raise SystemExit(f"Missing or stale team KB asset: {path}")
    else:
        # Refuse to overwrite a previous release or any unrelated user changes.
        output.mkdir(parents=True, exist_ok=True)
        conflicts = [output / name for name, content in prepared.items()
                     if (output / name).exists() and (output / name).read_bytes() != content]
        if conflicts:
            raise SystemExit("Existing team KB assets differ; review and version the export before replacing them")
        for name, content in prepared.items():
            path = output / name
            if not path.exists():
                with path.open("xb") as stream:
                    stream.write(content)
    print("PASS: 40 concepts, 40 explanations, 120 hints, 120 worked examples; 120 example answers checked")
    if args.completion:
        print("ARCHIVED PREVIEW: retains the original machine-checked review copy; use --approved for the approved release")


if __name__ == "__main__":
    main()
