"""The shipped team corpus must cover every concept and retain approved teaching prose."""
from collections import Counter
from dataclasses import replace
import json
from pathlib import Path
import sys

import pytest

ROOT = Path(__file__).resolve().parents[1]
for path in (ROOT / "backend", ROOT / "scripts/kb"):
    sys.path.insert(0, str(path))

from app.kb_projection import load_profile, project
from app.kb_contracts import KBChunk
from app.team_curriculum import team_source
import build_team_kb_assets as builder
from build_team_kb_assets import OUTPUT, assets, audit_corpus


def source_projection():
    registry, bank, origin, examples = team_source(include_completions=False)
    return project(registry, bank, load_profile(), origin=origin, examples=examples), bank


def test_shipped_team_assets_match_approved_sources_and_owner_coverage():
    prepared = assets()
    assert all((OUTPUT / name).read_bytes() == content for name, content in prepared.items())
    manifest = json.loads(prepared["manifest.json"])
    assert {owner: (row["concept_count"], row["chunk_count"]) for owner, row in manifest["by_owner"].items()} == {
        "Member 1": (13, 91), "Member 2": (13, 91), "Member 3": (14, 98)}
    chunks = json.loads(prepared["chunks.json"])
    assert Counter(chunk["kind"] for chunk in chunks) == {"explanation": 40, "hint": 120, "example": 120}
    assert all("reference_answer" not in chunk and "reference_steps" not in chunk for chunk in chunks)
    projection, _ = source_projection()
    assert chunks == [chunk.model_dump(mode="json") for chunk in projection.chunks]
    # The readable handoff must contain all published text, including every worked solution.
    readable = prepared["knowledge.md"].decode("utf-8")
    for chunk in chunks:
        assert chunk["content_id"] in readable
        assert all(part in readable for part in chunk["text"].split("\n\n"))


def test_missing_approved_example_cannot_be_called_a_complete_corpus():
    projection, bank = source_projection()
    incomplete = replace(projection, chunks=projection.chunks[:-1])
    with pytest.raises(ValueError, match="40 explanations, 120 hints and 120 worked examples"):
        audit_corpus(incomplete, bank)


def test_matching_totals_cannot_hide_missing_concept_coverage():
    projection, bank = source_projection()
    # Preserve the overall counts while moving a hint into another concept.
    chunks = list(projection.chunks)
    index = next(i for i, chunk in enumerate(chunks) if chunk.content_id == "A01-hint-1")
    target = next(chunk for chunk in chunks if chunk.content_id == "A04-hint-1")
    chunks[index] = target.model_copy(update={"content_id": "A04-extra-hint"})
    with pytest.raises(ValueError, match="Incomplete teaching coverage"):
        audit_corpus(replace(projection, chunks=tuple(chunks)), bank)


def test_example_without_worked_solution_is_rejected():
    projection, bank = source_projection()
    chunks = list(projection.chunks)
    index = next(i for i, chunk in enumerate(chunks) if chunk.kind == "example")
    chunks[index] = chunks[index].model_copy(update={"text": "Chỉ có đề bài, thiếu lời giải."})
    with pytest.raises(ValueError, match="Missing example prompt or worked solution"):
        audit_corpus(replace(projection, chunks=tuple(chunks)), bank)


def test_wrong_example_reference_is_detected_without_changing_source():
    projection, bank = source_projection()
    bank = bank.model_copy(deep=True)
    bank.packs[0].examples[0].reference_answer = "99999"
    with pytest.raises(ValueError, match="Wrong reference answer"):
        audit_corpus(projection, bank)


def test_completed_preview_has_280_chunks_and_cannot_inherit_human_approval():
    original = assets()
    prepared = assets(completion=True)
    assert all((builder.COMPLETION_OUTPUT / name).read_bytes() == content for name, content in prepared.items())
    approved = {chunk["content_id"]: chunk for chunk in json.loads(original["chunks.json"])}
    preview = json.loads(prepared["chunks.json"])
    assert len(preview) == 280
    revised = [chunk for chunk in preview if chunk != approved[chunk["content_id"]]]
    assert len(revised) == 8 and all(chunk["kind"] == "example" for chunk in revised)
    for chunk in revised:
        assert chunk["review"]["status"] == "machine_checked"
        assert chunk["review"]["human_reviewer"] is None and chunk["review"]["reviewed_at"] is None
        assert chunk["content_version"] != approved[chunk["content_id"]]["content_version"]
        assert chunk["text"].partition("\n\n")[0] == approved[chunk["content_id"]]["text"].partition("\n\n")[0]
    manifest = json.loads(prepared["manifest.json"])
    assert manifest["review_counts"] == {"human_approved": 272, "machine_checked": 8}
    assert "snapshot_id" not in manifest and manifest["usage"] == "editorial_preview_not_runtime_authorization"
    with pytest.raises(ValueError, match="require human review provenance"):
        KBChunk.model_validate(revised[0])
    assert original == assets()


def test_completion_draft_with_wrong_answer_is_rejected(tmp_path, monkeypatch):
    source = json.loads(builder.COMPLETION_SOURCE.read_bytes())
    next(item for item in source["examples"] if item["case_id"] == "D-E02-M1-ORIG02-EX-01")["answer"] = "x=7"
    path = tmp_path / "completion.json"
    path.write_text(json.dumps(source), encoding="utf-8")
    monkeypatch.setattr(builder, "COMPLETION_SOURCE", path)
    projection, bank = source_projection()
    with pytest.raises(ValueError, match="Wrong reference answer"):
        builder.complete_examples(projection, bank)
