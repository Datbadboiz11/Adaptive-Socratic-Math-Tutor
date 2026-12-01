"""Approved solution revisions preserve old packs and reject stale approval evidence."""
from collections import Counter
import json
from pathlib import Path
import shutil
import sys

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
sys.path.insert(0, str(ROOT / "scripts/kb"))

from app import team_completion
from app.kb_projection import load_profile, project
from app.team_curriculum import team_source
from build_team_kb_assets import APPROVED_OUTPUT, assets


def test_approved_revisions_publish_exactly_eight_new_solutions_in_280_chunks():
    old_registry, old_bank, origin, old_examples = team_source(include_completions=False)
    registry, bank, _, examples = team_source()
    before = project(old_registry, old_bank, load_profile(), origin=origin, examples=old_examples)
    after = project(registry, bank, load_profile(), origin=origin, examples=examples)
    assert before.snapshot_id != after.snapshot_id and not after.blocked
    assert Counter(chunk.kind for chunk in after.chunks) == {"explanation": 40, "hint": 120, "example": 120}
    old = {chunk.content_id: chunk for chunk in before.chunks}
    changed = {chunk.content_id for chunk in after.chunks if chunk.text != old[chunk.content_id].text}
    approval = json.loads(team_completion.APPROVAL_PATH.read_bytes())
    assert changed == set(approval["approved_content_ids"]) and len(changed) == 8
    for chunk in after.chunks:
        assert chunk.content_version != old[chunk.content_id].content_version
        assert chunk.provenance.pack_hash == old[chunk.content_id].provenance.pack_hash
        assert chunk.provenance.pack_version == old[chunk.content_id].provenance.pack_version
        assert chunk.review.status == "human_approved"
        if chunk.content_id in changed:
            assert chunk.review.human_reviewer == approval["review"]["human_reviewer"]
            assert chunk.family_id == old[chunk.content_id].family_id
            assert chunk.lineage_ids == old[chunk.content_id].lineage_ids
    assert [pack.model_dump(mode="json") for pack in bank.packs] == [
        pack.model_dump(mode="json") for pack in old_bank.packs]
    for name, content in assets(approved=True).items():
        assert (APPROVED_OUTPUT / name).read_bytes() == content


@pytest.fixture
def copied_approval(tmp_path, monkeypatch):
    approval = json.loads(team_completion.APPROVAL_PATH.read_bytes())
    for name in approval["source_file_sha256"]:
        path = tmp_path / name
        path.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(ROOT / name, path)
    path = tmp_path / "approval.json"
    path.write_text(json.dumps(approval), encoding="utf-8")
    monkeypatch.setattr(team_completion, "ROOT", tmp_path)
    monkeypatch.setattr(team_completion, "APPROVAL_PATH", path)
    return path, approval


@pytest.mark.parametrize("tamper", ["source", "preview", "unapproved", "partial", "snapshot"])
def test_modified_completion_cannot_reuse_the_users_approval(copied_approval, tamper):
    path, approval = copied_approval
    if tamper in ("source", "preview"):
        name = team_completion.SOURCE_NAME if tamper == "source" else "content/kb/team-completion-v1/knowledge.md"
        target = team_completion.ROOT / name
        target.write_bytes(target.read_bytes() + b"\nCHANGED")
    elif tamper == "unapproved":
        approval["review"]["status"] = "machine_checked"
    elif tamper == "partial":
        approval["approved_content_ids"].pop()
    else:
        approval["base_snapshot_id"] = "KB-" + "0" * 64
    path.write_text(json.dumps(approval), encoding="utf-8")
    with pytest.raises(ValueError, match="approval|hash|snapshot|eight"):
        team_completion.apply_completions(*team_source(include_completions=False))
