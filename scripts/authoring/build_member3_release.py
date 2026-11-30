"""Build the Member 3 release from its approved review bundle."""
from __future__ import annotations

import argparse
from datetime import datetime
import hashlib
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from app.authoring_runs import load_json  # noqa: E402
from app.content_authoring import ContentReview, DraftRequest, apply_review, check_draft, digest  # noqa: E402
from app.curriculum import ConceptPack, CurriculumRegistry, PilotBank, load_curriculum  # noqa: E402
from app.member2_foundation import load_workboard  # noqa: E402
from build_member1_release import _seed_preflight  # noqa: E402

DEFAULT_REVIEW_DIR = ROOT / "artifacts/member3-review-01"
DEFAULT_OUTPUT = ROOT / "content/authoring/batches/member3-original.v1"
USER_CONFIRMED_BASIS = "user_confirmed_approval"
REQUIRED_CHECKS = {"mathematics", "curriculum_scope", "pedagogy_language", "disclosure", "source_rights"}


def _file_hash(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _prepare(review_dir: Path, basis: str = USER_CONFIRMED_BASIS):
    if basis != USER_CONFIRMED_BASIS:
        raise ValueError("Member 3 release requires the recorded user_confirmed_approval basis")
    manifest = load_json(review_dir / "manifest.json")
    expected_artifacts = manifest.get("artifact_sha256", {})
    if not expected_artifacts:
        raise ValueError("Member 3 review bundle has no artifact checksums")
    for relative, expected in expected_artifacts.items():
        path = review_dir / relative
        if not path.is_file() or _file_hash(path) != expected:
            raise ValueError(f"Review bundle artifact checksum mismatch: {relative}")

    registry = CurriculumRegistry.model_validate_json(
        (review_dir / "registry-snapshot.json").read_text(encoding="utf-8"))
    draft_bank = PilotBank.model_validate_json((review_dir / "draft-bank.json").read_text(encoding="utf-8"))
    assignment = next(item for item in load_workboard().assignments if item.owner == "Member 3")
    assigned = set(assignment.concept_ids)
    if assignment.reviewer != "Member 1":
        raise ValueError("Workboard reviewer for Member 3 is not Member 1")
    if (set(manifest.get("member3_concepts", [])) != assigned
            or {pack.concept_id for pack in draft_bank.packs} != assigned
            or registry.content_version != draft_bank.content_version
            or manifest.get("content_version") != draft_bank.content_version):
        raise ValueError("Review bundle does not exactly match the Member 3 workboard scope")

    _, baseline_bank = load_curriculum(revision="v2")
    snapshot_concepts = {concept.concept_id: concept for concept in registry.concepts}
    approved_packs, reviews = [], {}
    release_registry = registry.model_dump(mode="json")
    release_concepts = {concept["concept_id"]: concept for concept in release_registry["concepts"]}

    for pack in draft_bank.packs:
        concept_id = pack.concept_id
        review_dir_for_concept = review_dir / concept_id
        request_path = review_dir_for_concept / "request.json"
        draft_path = review_dir_for_concept / "draft.json"
        review_path = review_dir_for_concept / "review-template.json"
        review_material = review_dir_for_concept / "review.md"
        request = DraftRequest.model_validate(load_json(request_path))
        draft = ConceptPack.model_validate(load_json(draft_path))
        if (request.concept_id != concept_id or draft.concept_id != concept_id
                or digest(draft.model_dump(mode="json")) != digest(pack.model_dump(mode="json"))
                or _file_hash(draft_path) != expected_artifacts[f"{concept_id}/draft.json"]):
            raise ValueError(f"Draft identity or checksum mismatch: {concept_id}")
        if _file_hash(request_path) != expected_artifacts[f"{concept_id}/request.json"]:
            raise ValueError(f"Request checksum mismatch: {concept_id}")

        raw_review = load_json(review_path)
        if raw_review.get("decision") != "approved":
            raise ValueError(f"{concept_id}: the review template is not approved")
        review = ContentReview.model_validate(raw_review)
        if (review.reviewer.strip().casefold() != assignment.reviewer.casefold()
                or set(review.checklist.model_dump()) != REQUIRED_CHECKS
                or any(value != "pass" for value in review.checklist.model_dump().values())):
            raise ValueError(f"{concept_id}: reviewer or approval checklist is incomplete")
        if review.pack_sha256 != digest(pack.model_dump(mode="json")):
            raise ValueError(f"{concept_id}: reviewed pack hash is stale")
        if review.reviewed_at > datetime.now(review.reviewed_at.tzinfo):
            raise ValueError(f"{concept_id}: review timestamp is in the future")
        checked = check_draft(pack, request, registry, baseline_bank)
        failures = [issue.model_dump() for issue in checked.issues
                    if issue.severity == "error" or issue.code == "partial_concept_scope"]
        if failures:
            raise ValueError(f"{concept_id} authoring checks failed: {failures}")
        approved = apply_review(pack, review, request, registry, baseline_bank)
        if approved is None or approved.review.status != "human_approved":
            raise ValueError(f"{concept_id}: apply_review did not produce an approved pack")
        approved_packs.append(approved)
        reviews[concept_id] = {
            "approved_pack_sha256": digest(approved.model_dump(mode="json")),
            "review": review.model_dump(mode="json"),
            "review_material_sha256": _file_hash(review_material),
        }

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
    projected = _seed_preflight(release_registry, approved_bank)
    return release_registry, approved_bank, reviews, projected


def _load_existing_release(path: Path):
    """Load and validate a checked-in Member 3 release without review artifacts."""
    manifest = load_json(path / "manifest.json")
    if (manifest.get("basis") != USER_CONFIRMED_BASIS
            or manifest.get("review_status") != "human_approved"):
        raise ValueError("Existing release is not a user-confirmed approval")

    raw_files = {
        name: (path / name).read_bytes()
        for name in ("registry-snapshot.json", "approved-bank.json")
    }
    if manifest.get("files_sha256") != {
        name: hashlib.sha256(raw).hexdigest() for name, raw in raw_files.items()
    }:
        raise ValueError("Existing release checksum mismatch")

    registry = CurriculumRegistry.model_validate_json(raw_files["registry-snapshot.json"])
    bank = PilotBank.model_validate_json(raw_files["approved-bank.json"])
    assignment = next(item for item in load_workboard().assignments if item.owner == "Member 3")
    assigned = set(assignment.concept_ids)
    record_ids = manifest.get("record_ids", {})
    if (assignment.reviewer != "Member 1"
            or {pack.concept_id for pack in bank.packs} != assigned
            or set(manifest.get("packs", {})) != assigned
            or set(record_ids) != assigned):
        raise ValueError("Existing release is outside the Member 3 workboard scope")
    if (manifest.get("content_version") != bank.content_version
            or registry.content_version != bank.content_version):
        raise ValueError("Existing release content versions do not match")
    if len(set(record_ids.values())) != len(assigned) or any(not value for value in record_ids.values()):
        raise ValueError("Member 3 release must preserve one distinct review ID per concept")

    for pack in bank.packs:
        concept_id = pack.concept_id
        item = manifest["packs"][concept_id]
        review = ContentReview.model_validate(item["review"])
        if (pack.review.status != "human_approved"
                or review.decision != "approved"
                or review.review_id != record_ids[concept_id]
                or review.reviewer != assignment.reviewer
                or review.reviewer != pack.review.human_reviewer
                or review.reviewed_at != pack.review.reviewed_at
                or item.get("approved_pack_sha256") != digest(pack.model_dump(mode="json"))):
            raise ValueError(f"Existing release approval provenance mismatch: {concept_id}")
    return registry, bank


def _write_new_directory(output: Path, registry: CurriculumRegistry, bank: PilotBank, reviews: dict,
                         basis: str = USER_CONFIRMED_BASIS):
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
        "record_ids": {concept_id: item["review"]["review_id"] for concept_id, item in reviews.items()},
        "review_status": "human_approved",
        "revision": output.name,
        "runtime_publication": False,
    }
    (output / "manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, sort_keys=True, indent=2) + "\n", encoding="utf-8", newline="\n"
    )
    return output


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--review-dir", type=Path, default=DEFAULT_REVIEW_DIR)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--basis", choices=(USER_CONFIRMED_BASIS,), default=USER_CONFIRMED_BASIS)
    args = parser.parse_args()
    try:
        registry, bank, reviews, projected = _prepare(args.review_dir.resolve(), args.basis)
        output = _write_new_directory(args.output, registry, bank, reviews, args.basis)
        print(json.dumps({
            "release": str(output.relative_to(ROOT)), "review_status": "human_approved",
            "basis": args.basis, "concepts": len(bank.packs), "problems": len(projected),
            "runtime_publication": False,
        }, ensure_ascii=False, indent=2))
        return 0
    except Exception as error:
        parser.error(str(error))


if __name__ == "__main__":
    raise SystemExit(main())
