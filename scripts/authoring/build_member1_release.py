"""Build a Member 1 release from complete, hash-matching review records.

The script never edits a draft or fills reviewer fields. Each per-concept
``review-template.json`` must contain a complete, hash-matching approval before
the release directory is created.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))

from app.authoring_runs import load_json  # noqa: E402  # pyright: ignore[reportMissingImports]
from app.content_authoring import ContentReview, apply_review, check_draft, digest  # noqa: E402  # pyright: ignore[reportMissingImports]
from app.curriculum import CurriculumRegistry, PilotBank, load_curriculum  # noqa: E402
from app.member2_foundation import load_workboard  # noqa: E402

DEFAULT_REVIEW_DIR = ROOT / "artifacts/member1-review-01"
DEFAULT_OUTPUT = ROOT / "content/authoring/batches/member1-original.v1"
REQUIRED_CHECKS = {"mathematics", "curriculum_scope", "pedagogy_language", "disclosure", "source_rights"}
USER_CONFIRMED_BASIS = "user_confirmed_approval"
INDEPENDENT_BASIS = "member2_independent_review_records"
USER_REVIEWER = "Người dùng (xác nhận duyệt 13 concept Member 1)"


def _file_hash(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _load_approved_review(path: Path, pack, reviewer_role: str) -> ContentReview:
    raw = load_json(path)
    if raw.get("decision") != "approved":
        raise ValueError(f"{path}: this concept has not received an approved Member 2 review")
    review = ContentReview.model_validate(raw)
    if set(review.checklist.model_dump()) != REQUIRED_CHECKS or any(
        status != "pass" for status in review.checklist.model_dump().values()
    ):
        raise ValueError(f"{path}: all independent review checklist entries must pass")
    if review.reviewer.strip().casefold() != reviewer_role.casefold():
        raise ValueError(f"{path}: expected reviewer role {reviewer_role!r}")
    if review.pack_sha256 != digest(pack.model_dump(mode="json")):
        raise ValueError(f"{path}: reviewed pack hash is stale")
    if review.reviewed_at > datetime.now(timezone.utc):
        raise ValueError(f"{path}: reviewed_at is in the future")
    return review


def _prepare(review_dir: Path):
    manifest = load_json(review_dir / "manifest.json")
    basis = manifest.get("basis", INDEPENDENT_BASIS)
    if basis not in (USER_CONFIRMED_BASIS, INDEPENDENT_BASIS):
        raise ValueError("Unsupported Member 1 review provenance basis")
    expected_artifacts = manifest.get("artifact_sha256", {})
    for required in ("registry-snapshot.json", "draft-bank.json"):
        path = review_dir / required
        if required not in expected_artifacts or _file_hash(path) != expected_artifacts[required]:
            raise ValueError(f"Review bundle artifact checksum mismatch: {required}")

    registry = CurriculumRegistry.model_validate_json((review_dir / "registry-snapshot.json").read_text(encoding="utf-8"))
    draft_bank = PilotBank.model_validate_json((review_dir / "draft-bank.json").read_text(encoding="utf-8"))
    assignment = next(item for item in load_workboard().assignments if item.owner == "Member 1")
    if assignment.reviewer != "Member 2":
        raise ValueError("Workboard reviewer for Member 1 is not Member 2")
    reviewer = USER_REVIEWER if basis == USER_CONFIRMED_BASIS else assignment.reviewer
    if basis == USER_CONFIRMED_BASIS and manifest.get("reviewer") != reviewer:
        raise ValueError("User-confirmed review metadata must identify its approval basis")
    assigned = set(assignment.concept_ids)
    if (set(manifest.get("member1_concepts", [])) != assigned
            or {pack.concept_id for pack in draft_bank.packs} != assigned
            or registry.content_version != draft_bank.content_version
            or manifest.get("content_version") != draft_bank.content_version):
        raise ValueError("Review bundle does not exactly match the Member 1 workboard scope")

    _, baseline_bank = load_curriculum(revision="v2")
    snapshot_concepts = {concept.concept_id: concept for concept in registry.concepts}
    approved_packs, reviews, release_registry = [], {}, registry.model_dump(mode="json")
    release_concepts = {concept["concept_id"]: concept for concept in release_registry["concepts"]}

    for pack in draft_bank.packs:
        concept_id = pack.concept_id
        artifact = f"{concept_id}/draft.json"
        path = review_dir / artifact
        if artifact not in expected_artifacts or _file_hash(path) != expected_artifacts[artifact]:
            raise ValueError(f"Review bundle artifact checksum mismatch: {artifact}")
        if digest(pack.model_dump(mode="json")) != manifest.get("packs", {}).get(concept_id, {}).get("pack_sha256"):
            raise ValueError(f"Draft pack checksum mismatch: {concept_id}")

        request_path = review_dir / f"{concept_id}/request.json"
        if (f"{concept_id}/request.json" not in expected_artifacts
                or _file_hash(request_path) != expected_artifacts[f"{concept_id}/request.json"]):
            raise ValueError(f"Review bundle artifact checksum mismatch: {concept_id}/request.json")
        request = load_json(request_path)
        from app.content_authoring import DraftRequest
        request = DraftRequest.model_validate(request)
        review_path = review_dir / f"{concept_id}/review-template.json"
        if (f"{concept_id}/review-template.json" not in expected_artifacts
                or _file_hash(review_path) != expected_artifacts[f"{concept_id}/review-template.json"]):
            raise ValueError(f"Review bundle artifact checksum mismatch: {concept_id}/review-template.json")
        review = _load_approved_review(review_path, pack, reviewer)
        review_material_path = review_dir / f"{concept_id}/review.md"
        if (f"{concept_id}/review.md" not in expected_artifacts
                or _file_hash(review_material_path) != expected_artifacts[f"{concept_id}/review.md"]):
            raise ValueError(f"Review bundle artifact checksum mismatch: {concept_id}/review.md")
        checked = check_draft(pack, request, registry, baseline_bank)
        if not checked.passed:
            raise ValueError(f"{concept_id} has machine-check errors; no release created")
        approved = apply_review(pack, review, request, registry, baseline_bank)
        if approved is None or approved.review.status != "human_approved":
            raise ValueError(f"{concept_id} approval did not produce an approved pack")
        approved_packs.append(approved)
        reviews[concept_id] = {
            "approved_pack_sha256": digest(approved.model_dump(mode="json")),
            "review": review.model_dump(mode="json"),
            "review_material_sha256": _file_hash(review_material_path),
        }

        # Approval metadata is copied into the release snapshot only after the
        # explicit review record above has passed validation.
        concept = release_concepts[concept_id]
        original = snapshot_concepts[concept_id]
        concept["review"] = {
            "status": "human_approved", "author": original.review.author,
            "source": original.review.source, "human_reviewer": review.reviewer,
            "reviewed_at": review.reviewed_at.isoformat(),
        }
        concept["alignment"]["status"] = "human_approved"
        concept["alignment"]["reviewer"] = review.reviewer

    release_registry = CurriculumRegistry.model_validate(release_registry)
    approved_bank = PilotBank(schema_version=draft_bank.schema_version,
                              content_version=draft_bank.content_version, packs=approved_packs)
    return release_registry, approved_bank, reviews, basis


def _seed_preflight(registry: CurriculumRegistry, bank: PilotBank) -> list[tuple[dict, dict, str, str]]:
    """Project every row before opening a DB transaction; refuse partial seeding."""
    from app.assessment_modes import ASSESSMENT_MODE, TASK_KINDS
    from app.runtime_demo_contract import project_demo_problem

    concepts = {concept.concept_id: concept for concept in registry.concepts}
    projected = []
    unsupported = []
    for pack in bank.packs:
        concept = concepts[pack.concept_id]
        for problem in pack.problems:
            if problem.task.kind not in TASK_KINDS:
                unsupported.append(f"{problem.case_id} ({problem.task.kind})")
                continue
            try:
                public_model = project_demo_problem(problem, pack.content_version)
            except Exception as error:
                unsupported.append(f"{problem.case_id} ({type(error).__name__})")
                continue
            public = public_model.model_dump(mode="json")
            private = {**public, "assessment_mode": ASSESSMENT_MODE,
                       "hint_ladder": [hint.text for hint in pack.hints],
                       "review": pack.review.model_dump(mode="json")}
            projected.append((public, private, f"TOPIC-{concept.concept_id}", problem.source_group))
    if unsupported:
        raise ValueError("DB seed refused; current public/runtime checker does not support: "
                         + ", ".join(unsupported[:12]))
    return projected


def _seed(projected, registry: CurriculumRegistry):
    from app.db import connect
    from app.manage import seed_problem

    title_by_topic = {f"TOPIC-{concept.concept_id}": concept.title for concept in registry.concepts}
    inserted = 0
    with connect() as connection:
        for topic_id, title in title_by_topic.items():
            if not any(row[2] == topic_id for row in projected):
                continue
            connection.execute("INSERT INTO topics VALUES (%s,%s) ON CONFLICT DO NOTHING", (topic_id, title))
        for public, private, topic_id, source_group in projected:
            inserted += seed_problem(connection, topic_id, source_group, public, private)
    return {"inserted": inserted, "total": len(projected), "transaction": "single", "human_review": "unchanged"}


def _load_existing_release(path: Path):
    manifest = load_json(path / "manifest.json")
    if (manifest.get("basis") != USER_CONFIRMED_BASIS
            or manifest.get("review_status") != "human_approved"):
        raise ValueError("Existing release is not a user-confirmed approval")
    raw_files = {name: (path / name).read_bytes() for name in ("registry-snapshot.json", "approved-bank.json")}
    if manifest.get("files_sha256") != {name: hashlib.sha256(raw).hexdigest() for name, raw in raw_files.items()}:
        raise ValueError("Existing release checksum mismatch")
    registry = CurriculumRegistry.model_validate_json(raw_files["registry-snapshot.json"])
    bank = PilotBank.model_validate_json(raw_files["approved-bank.json"])
    assignment = next(item for item in load_workboard().assignments if item.owner == "Member 1")
    assigned = set(assignment.concept_ids)
    if {pack.concept_id for pack in bank.packs} != assigned or set(manifest.get("packs", {})) != assigned:
        raise ValueError("Existing release is outside the Member 1 workboard scope")
    if manifest.get("content_version") != bank.content_version or registry.content_version != bank.content_version:
        raise ValueError("Existing release content versions do not match")
    record_id = manifest.get("record_id")
    if not isinstance(record_id, str) or not record_id:
        raise ValueError("Existing release has no batch review_id")
    for pack in bank.packs:
        item = manifest["packs"][pack.concept_id]
        review = ContentReview.model_validate(item["review"])
        if (pack.review.status != "human_approved" or review.decision != "approved"
                or review.review_id != record_id or review.reviewer != pack.review.human_reviewer
                or review.reviewed_at != pack.review.reviewed_at
                or item.get("approved_pack_sha256") != digest(pack.model_dump(mode="json"))):
            raise ValueError(f"Existing release approval provenance mismatch: {pack.concept_id}")
    return registry, bank


def _write_new_directory(output: Path, registry: CurriculumRegistry, bank: PilotBank, reviews: dict, basis: str):
    batch_root = (ROOT / "content/authoring/batches").resolve()
    output = output.resolve()
    if output == batch_root or not output.is_relative_to(batch_root):
        raise ValueError("Output must be a new directory under content/authoring/batches/")
    output.mkdir(parents=True, exist_ok=False)
    files = {
        "registry-snapshot.json": registry.model_dump(mode="json"),
        "approved-bank.json": bank.model_dump(mode="json"),
    }
    hashes = {}
    for name, value in files.items():
        payload = json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2) + "\n"
        (output / name).write_text(payload, encoding="utf-8", newline="\n")
        hashes[name] = hashlib.sha256(payload.encode("utf-8")).hexdigest()
    manifest = {
        "basis": basis,
        "content_version": bank.content_version,
        "files_sha256": hashes,
        "packs": reviews,
        "record_id": _single_review_id(reviews),
        "review_status": "human_approved",
        "revision": output.name,
        "runtime_publication": False,
    }
    (output / "manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, sort_keys=True, indent=2) + "\n", encoding="utf-8", newline="\n"
    )
    return output


def _single_review_id(reviews: dict) -> str:
    values = {item["review"]["review_id"] for item in reviews.values()}
    if len(values) != 1:
        raise ValueError("All 13 concept review records must use one shared Member 2 batch review_id")
    return next(iter(values))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--review-dir", type=Path, default=DEFAULT_REVIEW_DIR)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--seed", action="store_true", help="Seed into PostgreSQL after complete release validation")
    parser.add_argument("--seed-existing", type=Path,
                        help="Seed a previously exported, checksum-verified Member 1 release without rewriting it")
    args = parser.parse_args()
    try:
        if args.seed_existing:
            registry, bank = _load_existing_release(args.seed_existing.resolve())
            result = {"release": str(args.seed_existing.resolve().relative_to(ROOT)),
                      "review_status": "human_approved", "concepts": len(bank.packs),
                      "runtime_publication": False,
                      "db_seed": _seed(_seed_preflight(registry, bank), registry)}
            print(json.dumps(result, ensure_ascii=False, indent=2))
            return 0
        registry, bank, reviews, basis = _prepare(args.review_dir.resolve())
        _single_review_id(reviews)
        projected = _seed_preflight(registry, bank)
        output = _write_new_directory(args.output, registry, bank, reviews, basis)
        result = {"release": str(output.relative_to(ROOT)), "review_status": "human_approved",
                  "concepts": len(bank.packs), "basis": basis,
                  "seed_preflight": {"concepts": len(bank.packs), "problems": len(projected)},
                  "runtime_publication": False}
        if args.seed:
            result["db_seed"] = _seed(projected, registry)
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0
    except Exception as error:
        parser.error(str(error))


if __name__ == "__main__":
    raise SystemExit(main())
