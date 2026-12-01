"""Intake and publication gate for the Member 1 and Member 3 packs."""
import json
from functools import lru_cache
from pathlib import Path
from typing import Annotated

from pydantic import Field, TypeAdapter

from app.content_authoring import ContentReview, DraftRequest, apply_review
from app.contracts import Contract
from app.curriculum import ConceptPack, CurriculumBank, CurriculumRegistry, load_curriculum
from app.kb_contracts import ExamplePublication, Sha256
from app.manage import digest
from app.member2_foundation import load_workboard

ROOT = Path(__file__).resolve().parents[2]
ORIGIN = "content/authoring/batches/team-expansion.v1"
INTAKE = ROOT / ORIGIN


class IntakePack(Contract):
    owner: str
    reviewer_role: str
    draft: ConceptPack
    request: DraftRequest
    example_texts: list[Annotated[str, Field(min_length=1, max_length=2000)]] = Field(min_length=3, max_length=3)

    @property
    def material_sha256(self):
        return digest(self.model_dump(mode="json"))


class IntakeReview(Contract):
    material_sha256: Sha256
    review: ContentReview


@lru_cache(maxsize=1)
def intake_packs():
    raw = json.loads((INTAKE / "intake.json").read_bytes())
    packs = TypeAdapter(dict[str, IntakePack]).validate_python(raw["packs"])
    assigned = {cid: (row.owner, row.reviewer) for row in load_workboard().assignments
                if row.owner != "Member 2" for cid in row.concept_ids}
    if set(packs) != set(assigned):
        raise ValueError("Team intake must match the 27 assigned concepts")
    for cid, item in packs.items():
        if ((item.owner, item.reviewer_role) != assigned[cid]
                or item.draft.concept_id != cid or item.request.concept_id != cid
                or item.draft.review.status != "draft"):
            raise ValueError(f"Invalid intake scope or draft provenance: {cid}")
    return packs


def _registry_with_intake(base_registry, intake):
    data = base_registry.model_dump(mode="json")
    for concept in data["concepts"]:
        cid = concept["concept_id"]
        if cid in intake:
            concept["authoring_task_kinds"] = sorted({p.task.kind for p in intake[cid].draft.problems})
    return data


@lru_cache(maxsize=1)
def team_source(include_completions=True):
    from app.kb_projection import load_example_publications, load_source

    base_registry, base_bank, origin = load_source("member2-v2")
    examples = load_example_publications("member2-v2")
    intake = intake_packs()
    path = INTAKE / "reviews.json"
    if not path.exists():
        return base_registry, base_bank, origin, examples

    reviews = TypeAdapter(dict[str, IntakeReview]).validate_json(path.read_bytes())
    if not set(reviews).issubset(intake):
        raise ValueError("Team review refers to an unknown intake concept")
    registry_data = _registry_with_intake(base_registry, intake)
    registry = CurriculumRegistry.model_validate(registry_data)
    _, baseline = load_curriculum(revision="v2")
    concepts = {c["concept_id"]: c for c in registry_data["concepts"]}
    packs = list(base_bank.packs)
    for cid, entry in sorted(reviews.items()):
        item = intake[cid]
        if entry.material_sha256 != item.material_sha256:
            raise ValueError(f"Team review does not match the pack and worked examples: {cid}")
        authoring_registry = registry.model_copy(update={"content_version": item.request.content_version})
        pack = apply_review(item.draft, entry.review, item.request, authoring_registry, baseline)
        if pack is None:
            continue
        data = pack.model_dump(mode="json")
        data["content_version"] = pack.content_version.removesuffix("-draft") + "-review"
        pack = ConceptPack.model_validate(data)
        concept = concepts[cid]
        concept["pilot"] = True
        concept["review"] = data["review"]
        concept["alignment"].update(status="human_approved", reviewer=entry.review.reviewer)
        packs.append(pack)
        pack_hash = digest(data)
        for example, family, text in zip(pack.examples, item.request.families, item.example_texts, strict=True):
            examples.append(ExamplePublication(case_id=example.case_id, pack_hash=pack_hash,
                family_id=family.family_id, source_group=family.source_group,
                lineage_ids=[family.source_group], teaching_text=text, review=pack.review))
    if len(packs) == len(base_bank.packs):
        return base_registry, base_bank, origin, examples
    # The combined KB can evolve while each problem and its source-pack version stay immutable.
    version = "team-" + digest({"registry": registry_data, "packs": [p.model_dump(mode="json") for p in packs],
                                "examples": [e.model_dump(mode="json") for e in examples]})[:24]
    registry_data["content_version"] = version
    bank = CurriculumBank(schema_version="1.0.0", content_version=version, packs=packs)
    result = CurriculumRegistry.model_validate(registry_data), bank, ORIGIN, examples
    if include_completions:
        from app.team_completion import apply_completions

        return apply_completions(*result)
    return result
