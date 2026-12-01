"""Publish only explicit teaching projections from versioned, approved source content."""
from dataclasses import dataclass, replace
import hashlib
import json
from pathlib import Path

from pydantic import TypeAdapter

from app.curriculum import CURRENT_CURRICULUM_REVISION, CurriculumRegistry, PilotBank, load_curriculum
from app.kb_contracts import EmbeddingProfile, ExamplePublication, KBChunk, ChunkProvenance, KB_VERSION
from app.manage import digest
from app.member2_contracts import ContentSource

ROOT = Path(__file__).resolve().parents[2]
MEMBER2_SOURCE = ROOT / "content/authoring/batches/member2-original.v2"
MEMBER2_PUBLICATION = ROOT / "content/kb/member2-v2"
RELEASES = {
    "Member 1": (ROOT / "content/authoring/batches/member1-original.v1", ROOT / "content/kb/member1-v1"),
    "Member 2": (MEMBER2_SOURCE, MEMBER2_PUBLICATION),
    "Member 3": (ROOT / "content/authoring/batches/member3-original.v1", ROOT / "content/kb/member3-v1"),
}
RELEASE_DIRS = {"Member 1": "member1-original.v1", "Member 2": "member2-original.v2",
                "Member 3": "member3-original.v1"}
MANIFEST_REVISIONS = {"Member 1": "member1-original.v1", "Member 2": "M2-ORIG02",
                      "Member 3": "member3-original.v1"}
RUNTIME_REGISTRY_VERSION = "0.5.0-three-member-runtime"


def _file_hash(path):
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def _verified_member2_source():
    manifest = json.loads((MEMBER2_SOURCE / "manifest.json").read_text(encoding="utf-8"))
    if (manifest.get("review_status") != "human_approved"
            or manifest.get("content_version") != "0.4.0-member2-review"
            or manifest.get("basis") != "user_confirmed_approval"):
        raise ValueError("Member 2 source does not carry the approved review record")
    if set(manifest["files_sha256"]) != {"registry-snapshot.json", "approved-bank.json"}:
        raise ValueError("Member 2 source manifest must pin both approved source files")
    for name, expected in manifest["files_sha256"].items():
        path = MEMBER2_SOURCE / name
        if not path.is_file() or _file_hash(path) != expected:
            raise ValueError("Member 2 approved source hash mismatch: " + name)
    for name, expected in manifest["source_sha256"].items():
        path = (ROOT / name).resolve()
        if not path.is_relative_to(ROOT) or not path.is_file() or _file_hash(path) != expected:
            raise ValueError("Member 2 reviewed authoring source hash mismatch: " + name)
    registry = CurriculumRegistry.model_validate_json(
        (MEMBER2_SOURCE / "registry-snapshot.json").read_text(encoding="utf-8"))
    bank = PilotBank.model_validate_json(
        (MEMBER2_SOURCE / "approved-bank.json").read_text(encoding="utf-8"))
    if registry.content_version != bank.content_version or len(bank.packs) != 13:
        raise ValueError("Member 2 source must contain the approved 13-pack revision")
    if any(pack.review.status != "human_approved" for pack in bank.packs):
        raise ValueError("Member 2 source contains an unapproved pack")
    if set(manifest["packs"]) != {pack.concept_id for pack in bank.packs} or any(
            manifest["packs"][pack.concept_id]["approved_pack_sha256"] != digest(pack.model_dump(mode="json"))
            for pack in bank.packs):
        raise ValueError("Member 2 packs do not match their approval hashes")
    return registry, bank


def load_source(source="member2-v2"):
    if source == "team-v1":
        from app.team_curriculum import team_source

        registry, bank, origin, _ = team_source()
        return registry, bank, origin
    if source == "member2-v2":
        registry, bank = _verified_member2_source()
        return registry, bank, "content/authoring/batches/member2-original.v2"
    if source in ("member1-v1", "member3-v1"):
        owner = "Member 1" if source == "member1-v1" else "Member 3"
        registry, bank, _, _ = _verified_batch(owner)
        return registry, bank, f"content/authoring/batches/{RELEASE_DIRS[owner]}"
    if source == "curriculum":
        revision = CURRENT_CURRICULUM_REVISION
        registry, bank = load_curriculum(revision=revision)
        return registry, bank, f"content/curriculum/pilot.{revision}.json"
    raise ValueError("Unknown or retired versioned source")


@dataclass(frozen=True)
class ApprovedBatch:
    owner: str
    registry: CurriculumRegistry
    bank: PilotBank
    origin: str
    runtime_registry: CurriculumRegistry | None = None


def _verified_batch(owner):
    if owner == "Member 2":
        _verified_member2_source()
    directory, _ = RELEASES[owner]
    manifest_path = directory / "manifest.json"
    registry_path = directory / "registry-snapshot.json"
    bank_path = directory / "approved-bank.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    expected_files = {"registry-snapshot.json": _file_hash(registry_path),
                      "approved-bank.json": _file_hash(bank_path)}
    if (manifest.get("basis") != "user_confirmed_approval"
            or manifest.get("review_status") != "human_approved"
            or manifest.get("revision") != MANIFEST_REVISIONS[owner]
            or manifest.get("files_sha256") != expected_files):
        raise ValueError(f"{owner} release approval or checksum mismatch")
    registry = CurriculumRegistry.model_validate_json(registry_path.read_text(encoding="utf-8"))
    bank = PilotBank.model_validate_json(bank_path.read_text(encoding="utf-8"))
    from app.member2_foundation import load_workboard
    assignment = next(item for item in load_workboard().assignments if item.owner == owner)
    assigned = set(assignment.concept_ids)
    if (registry.content_version != bank.content_version
            or bank.content_version != manifest.get("content_version")
            or {pack.concept_id for pack in bank.packs} != assigned
            or set(manifest.get("packs", {})) != assigned
            or len(bank.packs) != len(assigned)):
        raise ValueError(f"{owner} release is outside its approved workboard scope")
    concepts = {concept.concept_id: concept for concept in registry.concepts}
    record_ids = manifest.get("record_ids", {})
    for pack in bank.packs:
        concept = concepts[pack.concept_id]
        record = manifest["packs"][pack.concept_id]
        review = record["review"]
        review_id = record_ids.get(pack.concept_id, manifest.get("record_id"))
        if (concept.review.status != "human_approved" or concept.alignment.status != "human_approved"
                or pack.review.status != "human_approved" or len(pack.problems) != 6
                or review.get("decision") != "approved" or review.get("review_id") != review_id
                or review.get("reviewer") != pack.review.human_reviewer
                or review.get("reviewed_at") != pack.review.reviewed_at.isoformat()
                or record.get("approved_pack_sha256") != digest(pack.model_dump(mode="json"))):
            raise ValueError(f"{owner} {pack.concept_id} approval record is incomplete or stale")
    return registry, bank, manifest, assignment


def load_approved_batches():
    """Load and verify all three immutable reviewed releases for one runtime snapshot."""
    from app.curriculum import load_curriculum

    base_registry, _ = load_curriculum(revision="v2")
    concepts = {item.concept_id: item for item in base_registry.concepts}
    batches = []
    covered = set()
    for owner in ("Member 1", "Member 2", "Member 3"):
        source_registry, bank, _, assignment = _verified_batch(owner)
        source_concepts = {item.concept_id: item for item in source_registry.concepts}
        assigned = set(assignment.concept_ids)
        for concept_id in assigned:
            source_concept = source_concepts[concept_id]
            baseline = concepts[concept_id]
            source_shape = source_concept.model_dump(mode="json")
            baseline_shape = baseline.model_dump(mode="json")
            for shape in (source_shape, baseline_shape):
                shape.pop("review", None)
                shape.pop("pilot", None)
                shape.pop("authoring_task_kinds", None)
                alignment = shape.get("alignment")
                if alignment is not None:
                    alignment.pop("status", None)
                    alignment.pop("reviewer", None)
            if source_shape != baseline_shape:
                raise ValueError(f"{owner} {concept_id} scope differs from canonical registry.v2")
            concepts[concept_id] = source_concept
        if covered.intersection(assigned):
            raise ValueError("Approved workboard assignments overlap")
        covered.update(assigned)
        batches.append(ApprovedBatch(owner, source_registry, bank,
                                     f"content/authoring/batches/{RELEASE_DIRS[owner]}"))
    if covered != set(concepts):
        raise ValueError("Approved releases do not cover the full canonical concept registry")
    merged_registry = CurriculumRegistry.model_validate({
        **base_registry.model_dump(mode="json"),
        "content_version": RUNTIME_REGISTRY_VERSION,
        "concepts": [concepts[item.concept_id].model_dump(mode="json") for item in base_registry.concepts],
    })
    return [replace(batch, runtime_registry=merged_registry) for batch in batches]


def load_example_publications(source):
    """Load an explicit, hash-pinned publication set; draft sources have none."""
    if source == "team-v1":
        from app.team_curriculum import team_source

        return team_source()[3]
    if source == "all":
        batches = []
        for owner, key in (("Member 1", "member1-v1"), ("Member 2", "member2-v2"), ("Member 3", "member3-v1")):
            batches.extend(load_example_publications(key))
        return batches
    if source in ("member1-v1", "member3-v1"):
        return _load_member_publications(source)
    if source != "member2-v2":
        return []
    manifest_path = MEMBER2_PUBLICATION / "manifest.json"
    examples_path = MEMBER2_PUBLICATION / "example-publications.json"
    if not manifest_path.is_file() or not examples_path.is_file():
        raise ValueError("Member 2 example publication assets are missing")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    source_manifest = MEMBER2_SOURCE / "manifest.json"
    expected = {
        "content/authoring/batches/member2-original.v2/manifest.json": _file_hash(source_manifest),
        "content/authoring/batches/member2-original.v2/approved-bank.json": _file_hash(MEMBER2_SOURCE / "approved-bank.json"),
        "content/authoring/batches/member2-original.v2/registry-snapshot.json": _file_hash(MEMBER2_SOURCE / "registry-snapshot.json"),
        "content/kb/member2-v2/example-publications.json": _file_hash(examples_path),
    }
    source_record = json.loads(source_manifest.read_text(encoding="utf-8"))
    expected.update(source_record["source_sha256"])
    if (manifest.get("source_file_sha256") != expected
            or manifest.get("content_version") != "0.4.0-member2-review"
            or manifest.get("concept_count") != 13
            or manifest.get("example_count") != 39):
        raise ValueError("Member 2 publication manifest is incomplete or stale")
    publications = TypeAdapter(list[ExamplePublication]).validate_json(
        examples_path.read_text(encoding="utf-8"))
    if len(publications) != 39 or any(item.review.status != "human_approved" for item in publications):
        raise ValueError("All 39 example publications require approved provenance")
    return publications


def _load_member_publications(source):
    owner = "Member 1" if source == "member1-v1" else "Member 3"
    release, publication_root = RELEASES[owner]
    publication_manifest_path = publication_root / "manifest.json"
    examples_path = publication_root / "example-publications.json"
    manifest = json.loads(publication_manifest_path.read_text(encoding="utf-8"))
    release_manifest_path = release / "manifest.json"
    registry_path = release / "registry-snapshot.json"
    bank_path = release / "approved-bank.json"
    registry, bank, release_manifest, _ = _verified_batch(owner)
    ids = [pack.concept_id for pack in bank.packs]
    expected_release_files = {
        f"content/authoring/batches/{RELEASE_DIRS[owner]}/manifest.json": _file_hash(release_manifest_path),
        f"content/authoring/batches/{RELEASE_DIRS[owner]}/registry-snapshot.json": _file_hash(registry_path),
        f"content/authoring/batches/{RELEASE_DIRS[owner]}/approved-bank.json": _file_hash(bank_path),
        f"content/kb/{'member1-v1' if owner == 'Member 1' else 'member3-v1'}/example-publications.json": _file_hash(examples_path),
    }
    review_hashes = manifest.get("review_material_sha256", {})
    review_prefix = "artifacts/member1-review-02" if owner == "Member 1" else "artifacts/member3-review-01"
    expected_review_hashes = {f"{review_prefix}/{concept_id}/review.md": review_hashes[concept_id]
                              for concept_id in ids if concept_id in review_hashes}
    actual_source_hashes = manifest.get("source_file_sha256", {})
    expected_sources = {**expected_release_files, **expected_review_hashes}
    version = "0.2.1-member1-kb-examples" if owner == "Member 1" else "0.1.1-member3-kb-examples"
    expected_count = len(bank.packs) * 3
    if (manifest.get("owner") != owner or manifest.get("revision") != MANIFEST_REVISIONS[owner]
            or manifest.get("content_version") != bank.content_version
            or manifest.get("example_content_version") != version
            or manifest.get("concept_ids") != ids or manifest.get("concept_count") != len(ids)
            or manifest.get("example_count") != expected_count
            or manifest.get("expected_runtime_chunk_count") != len(bank.packs) * 7
            or set(review_hashes) != set(ids)
            or any(len(value) != 64 for value in review_hashes.values())
            or actual_source_hashes != expected_sources):
        raise ValueError(f"{owner} example publication manifest is incomplete or stale")
    record_ids = release_manifest.get("record_ids", {})
    expected_record_ids = {pack.concept_id: record_ids.get(pack.concept_id, release_manifest.get("record_id"))
                           for pack in bank.packs}
    if manifest.get("review_record_ids") != expected_record_ids:
        raise ValueError(f"{owner} review record IDs do not match the approved release")
    publications = TypeAdapter(list[ExamplePublication]).validate_json(examples_path.read_text(encoding="utf-8"))
    packs = {pack.concept_id: pack for pack in bank.packs}
    expected_examples = {example.case_id: pack for pack in bank.packs for example in pack.examples}
    if len(publications) != expected_count or {item.case_id for item in publications} != set(expected_examples):
        raise ValueError(f"{owner} publications do not cover the approved examples")
    for item in publications:
        pack = expected_examples[item.case_id]
        if (item.content_version != version or item.pack_hash != digest(pack.model_dump(mode="json"))
                or item.review.status != "human_approved"
                or item.review.human_reviewer != pack.review.human_reviewer
                or item.review.reviewed_at != pack.review.reviewed_at):
            raise ValueError(f"{owner} {item.case_id} publication is not bound to its approved pack")
    return publications


@dataclass(frozen=True)
class Projection:
    namespace: str
    registry: CurriculumRegistry
    registry_hash: str
    bank_hash: str
    profile: EmbeddingProfile
    chunks: tuple[KBChunk, ...]
    blocked: tuple[dict, ...]
    origin: str
    source_registry_hashes: tuple[str, ...] = ()

    @property
    def manifest(self):
        manifest = {"version": KB_VERSION, "namespace": self.namespace, "synthetic_fixture": self.namespace != "runtime",
                    "registry_version": self.registry.content_version, "registry_hash": self.registry_hash,
                    "bank_hash": self.bank_hash, "profile_id": self.profile.profile_id, "origin": self.origin,
                    "chunks": [{"content_id": c.content_id, "content_version": c.content_version,
                                "content_hash": c.content_hash, "text_hash": c.text_hash} for c in self.chunks]}
        if self.source_registry_hashes:
            manifest["source_registry_hashes"] = list(self.source_registry_hashes)
        return manifest

    @property
    def snapshot_id(self):
        return "KB-" + digest(self.manifest)

    def validate(self):
        # Detect in-memory mutation as well as malformed hand-built projections.
        rebuilt = CurriculumRegistry.model_validate(self.registry.model_dump(mode="json"))
        if digest(rebuilt.model_dump(mode="json")) != self.registry_hash:
            raise ValueError("Registry changed after projection")
        if self.namespace == "runtime" and self.profile.provider == "synthetic_fixture":
            raise ValueError("Synthetic embeddings cannot be published to runtime")
        from pydantic import TypeAdapter
        from app.kb_contracts import Namespace
        TypeAdapter(Namespace).validate_python(self.namespace)
        keys = [(c.content_id, c.content_version) for c in self.chunks]
        if len(set(keys)) != len(keys):
            raise ValueError("Duplicate projected chunk/version")
        concepts = {c.concept_id: c for c in rebuilt.concepts}
        for chunk in self.chunks:
            KBChunk.model_validate(chunk.model_dump(mode="json"))
            concept = concepts[chunk.concept_id]
            if (chunk.provenance.registry_hash not in {self.registry_hash, *self.source_registry_hashes}
                    or (chunk.kind != "example" and chunk.content_version not in
                        (chunk.provenance.pack_version, rebuilt.content_version))
                    or concept.review.status != "human_approved" or concept.alignment.status != "human_approved"
                    or not set(chunk.skill_ids).issubset({s.skill_id for s in concept.skills})
                    or set(chunk.grade_levels) != set(concept.alignment.grade_levels)
                    or chunk.provenance.alignment_source_id != concept.alignment.source_id
                    or chunk.provenance.alignment_locator != concept.alignment.locator):
                raise ValueError("Chunk provenance or registry permission mismatch")
        return self


def project(registry, bank, profile, *, namespace="runtime", origin="versioned source", examples=()):
    registry = CurriculumRegistry.model_validate(registry.model_dump(mode="json"))
    bank = type(bank).model_validate(bank.model_dump(mode="json"))
    profile = EmbeddingProfile.model_validate(profile.model_dump(mode="json"))
    if registry.content_version != bank.content_version:
        raise ValueError("Registry/bank versions disagree")
    registry_hash = digest(registry.model_dump(mode="json"))
    concepts = {c.concept_id: c for c in registry.concepts}
    publications = {}
    for item in examples:
        item = ExamplePublication.model_validate(item.model_dump(mode="json"))
        if item.case_id in publications:
            raise ValueError("Duplicate example publication")
        publications[item.case_id] = item
    known_examples = {e.case_id for p in bank.packs for e in p.examples}
    if set(publications).difference(known_examples):
        raise ValueError("Example publication references an unknown case")
    chunks, blocked = [], []
    combined_version = None if isinstance(bank, PilotBank) else registry.content_version
    for pack in bank.packs:
        concept = concepts.get(pack.concept_id)
        if concept is None:
            raise ValueError("Pack references unknown concept")
        skills = {s.skill_id for s in concept.skills}
        if any(p.primary_skill_id not in skills for p in pack.problems):
            raise ValueError("Pack references an invalid concept/skill pair")
        if any(item.task.kind not in concept.authoring_task_kinds for item in [*pack.problems, *pack.examples]):
            raise ValueError("Pack task kind exceeds concept scope")
        reasons = [name for name, ok in (("concept_review", concept.review.status == "human_approved"),
            ("alignment_review", concept.alignment.status == "human_approved"), ("pack_review", pack.review.status == "human_approved")) if not ok]
        if reasons:
            blocked.append({"concept_id": pack.concept_id, "reasons": reasons})
            continue
        pack_hash = digest(pack.model_dump(mode="json"))
        provenance = ChunkProvenance(registry_hash=registry_hash, pack_hash=pack_hash, pack_version=pack.content_version,
            origin=origin, alignment_source_id=concept.alignment.source_id, alignment_locator=concept.alignment.locator)
        source = ContentSource(source_id="PACK-" + pack.concept_id, title=pack.review.source, locator=origin + "#" + pack.concept_id)
        common = dict(content_version=combined_version or pack.content_version, concept_id=pack.concept_id,
            skill_ids=sorted(skills), grade_levels=concept.alignment.grade_levels, review=pack.review, source=source, provenance=provenance)
        chunks.append(KBChunk(**common, content_id=pack.concept_id + "-explanation", kind="explanation",
                              text=pack.explanation, hint_level=0, disclosure="conceptual"))
        for hint in pack.hints:
            chunks.append(KBChunk(**common, content_id=f"{pack.concept_id}-hint-{hint.level}", kind="hint",
                                  text=hint.text, hint_level=hint.level, disclosure=hint.disclosure))
        for example in pack.examples:
            item = publications.get(example.case_id)
            if not item or item.review.status != "human_approved":
                blocked.append({"case_id": example.case_id, "reasons": ["missing_reviewed_example_metadata"]})
                continue
            if item.pack_hash != pack_hash:
                raise ValueError("Example approval belongs to a different pack revision")
            metadata = {**common, "review": item.review,
                        "content_version": combined_version or item.content_version or pack.content_version}
            chunks.append(KBChunk(**metadata, content_id=example.case_id, kind="example", text=item.teaching_text,
                hint_level=3, disclosure="different_example", difficulty=item.difficulty, problem_id=example.case_id,
                source_group=item.source_group, family_id=item.family_id, lineage_ids=item.lineage_ids))
    return Projection(namespace, registry, registry_hash, digest(bank.model_dump(mode="json")), profile,
        tuple(sorted(chunks, key=lambda c: (c.content_id, c.content_version))), tuple(blocked), origin).validate()


def project_all(batches, profile, *, namespace="runtime", examples=()):
    """Merge the three approved batch projections under one canonical registry."""
    batches = list(batches)
    if {batch.owner for batch in batches} != {"Member 1", "Member 2", "Member 3"}:
        raise ValueError("A runtime all-source projection requires all three approved batches")
    runtime_registries = [batch.runtime_registry for batch in batches]
    if any(registry is None for registry in runtime_registries):
        raise ValueError("All-source batches must be loaded with their merged runtime registry")
    registry = runtime_registries[0]
    if any(digest(item.model_dump(mode="json")) != digest(registry.model_dump(mode="json"))
           for item in runtime_registries[1:]):
        raise ValueError("Approved batch registry snapshots do not share one canonical registry")
    registry_hash = digest(registry.model_dump(mode="json"))
    example_by_case = {item.case_id: item for item in examples}
    concept_ids = set()
    chunks = []
    blocked = []
    bank_hashes = {}
    for batch in batches:
        ids = {pack.concept_id for pack in batch.bank.packs}
        if concept_ids.intersection(ids):
            raise ValueError("Approved batches contain overlapping concepts")
        concept_ids.update(ids)
        source_registry = batch.registry
        if source_registry.content_version != batch.bank.content_version:
            raise ValueError(f"{batch.owner} bank and source registry versions disagree")
        cases = {example.case_id for pack in batch.bank.packs for example in pack.examples}
        source_examples = [example_by_case[case_id] for case_id in sorted(cases) if case_id in example_by_case]
        source_projection = project(source_registry, batch.bank, profile, namespace=namespace,
                                    origin=batch.origin, examples=source_examples)
        bank_hashes[batch.owner] = digest(batch.bank.model_dump(mode="json"))
        chunks.extend(source_projection.chunks)
        blocked.extend(source_projection.blocked)
    if len(concept_ids) != len(registry.concepts):
        raise ValueError("Approved batches do not cover every concept in the canonical registry")
    if len({(chunk.content_id, chunk.content_version) for chunk in chunks}) != len(chunks):
        raise ValueError("Approved batches contain duplicate KB chunk identities")
    combined = Projection(namespace, registry, registry_hash, digest(bank_hashes), profile,
                          tuple(sorted(chunks, key=lambda chunk: (chunk.content_id, chunk.content_version))),
                          tuple(blocked), "approved Member 1, Member 2 and Member 3 releases",
                          tuple(sorted({digest(batch.registry.model_dump(mode="json")) for batch in batches})))
    return combined.validate()


def load_profile(path=None):
    path = path or ROOT / "content/kb/embedding-profile.v1.json"
    return EmbeddingProfile.model_validate_json(Path(path).read_text(encoding="utf-8"))
