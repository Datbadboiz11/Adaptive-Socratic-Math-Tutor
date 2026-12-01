"""Apply explicitly approved example revisions without changing reviewed source packs."""
import hashlib
import json
from pathlib import Path

from app.authoring_math import audit_case
from app.contracts import Review
from app.curriculum import CurriculumBank, CurriculumRegistry
from app.final_answer import is_final_form
from app.kb_contracts import ExamplePublication
from app.manage import digest

ROOT = Path(__file__).resolve().parents[2]
APPROVAL_PATH = ROOT / "content/authoring/team-kb-completion-approval.v1.json"
SOURCE_NAME = "content/authoring/team-kb-completion.v1.json"
PREVIEW_FILES = {"content/kb/team-completion-v1/" + name for name in ("chunks.json", "knowledge.md", "manifest.json")}


def apply_completions(registry, bank, origin, examples):
    if not APPROVAL_PATH.exists():
        return registry, bank, origin, examples
    approval = json.loads(APPROVAL_PATH.read_bytes())
    review = Review.model_validate(approval["review"])
    if (approval["basis"] != "user_confirmed_approval" or review.status != "human_approved"
            or set(approval["source_file_sha256"]) != PREVIEW_FILES | {SOURCE_NAME}):
        raise ValueError("Example completion requires explicit approval of the source and preview")
    for name, expected in approval["source_file_sha256"].items():
        if hashlib.sha256((ROOT / name).read_bytes()).hexdigest() != expected:
            raise ValueError("Approved example completion source or preview hash mismatch")
    from app.kb_projection import load_profile, project

    base = project(registry, bank, load_profile(), origin=origin, examples=examples)
    specification = json.loads((ROOT / SOURCE_NAME).read_bytes())
    if (approval["base_snapshot_id"] != base.snapshot_id
            or specification["base_snapshot_id"] != base.snapshot_id):
        raise ValueError("Example completion approval targets a different base snapshot")
    revisions = {item["case_id"]: item for item in specification["examples"]}
    if (len(revisions) != 8 or len(specification["examples"]) != 8
            or set(approval["approved_content_ids"]) != set(revisions)
            or len(approval["approved_content_ids"]) != 8
            or approval["content_version"] == specification["content_version"]):
        raise ValueError("Example completion approval must cover exactly eight new revisions")
    preview = {item["content_id"]: item for item in json.loads(
        (ROOT / "content/kb/team-completion-v1/chunks.json").read_bytes())}
    cases = {case.case_id: case for pack in bank.packs for case in pack.examples}
    if not set(revisions).issubset({item.case_id for item in examples}):
        raise ValueError("Example completion references an unknown publication")
    publications = []
    for publication in examples:
        item = revisions.get(publication.case_id)
        if item:
            case = cases[publication.case_id].model_copy(deep=True)
            case.reference_answer = item["answer"]
            case.reference_steps = [item["answer"]]
            audit_case(case)
            if not is_final_form(case.task.kind, case.task.expression, item["answer"]):
                raise ValueError("Completed example answer is not in final form")
            text = publication.teaching_text.partition("\n\n")[0] + "\n\n" + item["worked"]
            if preview[publication.case_id]["text"] != text:
                raise ValueError("Completed example differs from the preview approved by the user")
            data = publication.model_dump(mode="json")
            data.update(teaching_text=text, content_version=approval["content_version"],
                        review=review.model_dump(mode="json"))
            publication = ExamplePublication.model_validate(data)
        publications.append(publication)
    # A new combined version keeps old snapshots usable and pack withdrawal effective.
    version = "team-" + digest({"base_snapshot_id": base.snapshot_id, "approval": approval,
                                "publications": [item.model_dump(mode="json") for item in publications]})[:24]
    registry_data = registry.model_dump(mode="json")
    registry_data["content_version"] = version
    updated_bank = CurriculumBank(schema_version=bank.schema_version, content_version=version, packs=bank.packs)
    return CurriculumRegistry.model_validate(registry_data), updated_bank, origin, publications
