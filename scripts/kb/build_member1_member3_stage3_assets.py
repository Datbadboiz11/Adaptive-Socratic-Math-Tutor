"""Build/check hash-pinned reviewed teaching publications for Member 1 and 3."""
import argparse
import hashlib
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
for path in (ROOT / "backend", ROOT):
    sys.path.insert(0, str(path))

from app.content_authoring import digest  # noqa: E402
from app.curriculum import CurriculumRegistry, PilotBank  # noqa: E402
from app.kb_contracts import ExamplePublication  # noqa: E402
from app.member2_foundation import load_workboard  # noqa: E402


SOURCES = {
    "Member 1": {
        "revision": "member1-original.v1",
        "review_dir": "artifacts/member1-review-02",
        "output": "content/kb/member1-v1",
        "example_version": "0.2.1-member1-kb-examples",
        "example_prefix": "EXAMPLE-M1-ORIG01",
    },
    "Member 3": {
        "revision": "member3-original.v1",
        "review_dir": "artifacts/member3-review-01",
        "output": "content/kb/member3-v1",
        "example_version": "0.1.1-member3-kb-examples",
        "example_prefix": "EXAMPLE-M3-ORIG01",
    },
}


def sha256_bytes(payload: bytes) -> str:
    return hashlib.sha256(payload).hexdigest()


def json_bytes(value) -> bytes:
    return (json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2) + "\n").encode("utf-8")


def _source_assets(owner: str, configuration: dict):
    batch = ROOT / "content/authoring/batches" / configuration["revision"]
    release_manifest_path = batch / "manifest.json"
    registry_path = batch / "registry-snapshot.json"
    bank_path = batch / "approved-bank.json"
    manifest = json.loads(release_manifest_path.read_text(encoding="utf-8"))
    registry = CurriculumRegistry.model_validate_json(registry_path.read_bytes())
    bank = PilotBank.model_validate_json(bank_path.read_bytes())
    expected_files = {
        "registry-snapshot.json": sha256_bytes(registry_path.read_bytes()),
        "approved-bank.json": sha256_bytes(bank_path.read_bytes()),
    }
    if (manifest.get("basis") != "user_confirmed_approval"
            or manifest.get("review_status") != "human_approved"
            or manifest.get("files_sha256") != expected_files
            or registry.content_version != bank.content_version
            or manifest.get("content_version") != bank.content_version):
        raise ValueError(f"{owner} release is not an intact user-confirmed approval")

    assignment = next(row for row in load_workboard().assignments if row.owner == owner)
    assigned = set(assignment.concept_ids)
    if ({pack.concept_id for pack in bank.packs} != assigned
            or set(manifest.get("packs", {})) != assigned):
        raise ValueError(f"{owner} release does not exactly match the workboard scope")

    publications = []
    review_material_hashes = {}
    for pack in bank.packs:
        concept_id = pack.concept_id
        record = manifest["packs"][concept_id]
        review = record["review"]
        review_id = manifest.get("record_ids", {}).get(concept_id, manifest.get("record_id"))
        if (pack.review.status != "human_approved"
                or review.get("decision") != "approved"
                or review.get("review_id") != review_id
                or review.get("reviewer") != pack.review.human_reviewer
                or review.get("reviewed_at") != pack.review.reviewed_at.isoformat()
                or any(value != "pass" for value in review.get("checklist", {}).values())
                or record.get("approved_pack_sha256") != digest(pack.model_dump(mode="json"))):
            raise ValueError(f"{owner} {concept_id} release approval does not match its pack")

        review_path = ROOT / configuration["review_dir"] / concept_id / "review.md"
        review_payload = review_path.read_bytes()
        review_hash = sha256_bytes(review_payload)
        if record.get("review_material_sha256") != review_hash:
            raise ValueError(f"{owner} {concept_id} review material hash is stale")
        review_material_hashes[concept_id] = review_hash
        material = review_payload.decode("utf-8")
        # review.md hashes the exact draft reviewed before approval metadata was
        # applied.  The release manifest separately hashes the approved pack.
        if f"SHA-256 của pack `{review['pack_sha256']}`" not in material:
            raise ValueError(f"{owner} {concept_id} review material names a different reviewed draft hash")

        sections = material.split("**Ví dụ** ")[1:]
        if len(sections) != len(pack.examples) or len(pack.examples) != 3:
            raise ValueError(f"{owner} {concept_id} must have exactly three reviewed example sections")
        for index, (section, example) in enumerate(zip(sections, pack.examples), start=1):
            marker = "\n\nDạng đáp án dùng trong checker "
            if marker not in section:
                raise ValueError(f"{owner} {concept_id} example {index} lacks the checker boundary")
            teaching_text = section.split(marker, 1)[0].strip()
            related_problem = pack.problems[(index - 1) * 2]
            publications.append(ExamplePublication(
                case_id=example.case_id,
                content_version=configuration["example_version"],
                pack_hash=digest(pack.model_dump(mode="json")),
                family_id=related_problem.family_id,
                source_group=f"{configuration['example_prefix']}-{concept_id}-{index}",
                lineage_ids=[related_problem.source_group, related_problem.family_id],
                difficulty=None,
                teaching_text=teaching_text,
                review=pack.review,
            ))

    if len(publications) != len(bank.packs) * 3:
        raise ValueError(f"{owner} example publication coverage is incomplete")
    return registry, bank, manifest, publications, review_material_hashes


def assets():
    artifacts = {}
    for owner, configuration in SOURCES.items():
        registry, bank, release_manifest, publications, material_hashes = _source_assets(owner, configuration)
        output = ROOT / configuration["output"]
        publication_payload = json_bytes([item.model_dump(mode="json") for item in publications])
        source_prefix = f"content/authoring/batches/{configuration['revision']}"
        source_hashes = {
            f"{source_prefix}/manifest.json": sha256_bytes((ROOT / source_prefix / "manifest.json").read_bytes()),
            f"{source_prefix}/registry-snapshot.json": sha256_bytes((ROOT / source_prefix / "registry-snapshot.json").read_bytes()),
            f"{source_prefix}/approved-bank.json": sha256_bytes((ROOT / source_prefix / "approved-bank.json").read_bytes()),
            f"{configuration['output']}/example-publications.json": sha256_bytes(publication_payload),
        }
        review_prefix = configuration["review_dir"]
        source_hashes.update({f"{review_prefix}/{concept_id}/review.md": value
                              for concept_id, value in material_hashes.items()})
        publication_manifest = {
            "publication_version": "member1-member3-kb-publication-1.0.0",
            "owner": owner,
            "revision": configuration["revision"],
            "content_version": bank.content_version,
            "example_content_version": configuration["example_version"],
            "concept_ids": [pack.concept_id for pack in bank.packs],
            "concept_count": len(bank.packs),
            "pack_count": len(bank.packs),
            "explanation_hint_chunk_count": len(bank.packs) * 4,
            "example_count": len(publications),
            "expected_runtime_chunk_count": len(bank.packs) * 7,
            "review_basis": "Verbatim example prompts and worked explanations extracted from hash-matched, approved review materials; no new human review claimed.",
            "review_record_ids": {
                pack.concept_id: release_manifest.get("record_ids", {}).get(
                    pack.concept_id, release_manifest.get("record_id"))
                for pack in bank.packs
            },
            "review_material_sha256": material_hashes,
            "source_file_sha256": source_hashes,
        }
        artifacts[output / "example-publications.json"] = publication_payload
        artifacts[output / "manifest.json"] = json_bytes(publication_manifest)
    return artifacts


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    generated = assets()
    for path, payload in generated.items():
        if args.check:
            if not path.is_file() or path.read_bytes() != payload:
                raise ValueError("Missing or stale KB asset: " + str(path.relative_to(ROOT)))
        else:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(payload)
    print(json.dumps({"status": "passed", "mode": "check" if args.check else "write",
                      "files": len(generated), "concepts": 27, "examples": 81}, ensure_ascii=True))


if __name__ == "__main__":
    main()
