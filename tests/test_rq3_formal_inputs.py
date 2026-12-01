"""Exercise the formal input check with isolated, synthetic reviews."""
from copy import deepcopy
from pathlib import Path
import sys

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from scripts.retrieval import check_rq3_formal_inputs as formal
from research.retrieval.dataset import json_bytes, make_workset, review_template, sha256


@pytest.fixture(scope="module")
def corpus():
    return formal.approved_corpus("member2-v2")


@pytest.fixture
def bundle(tmp_path, corpus):
    documents, profile_id = corpus
    source = {}
    for document in documents["documents"]:
        source.setdefault((document["concept_id"], document["kind"]), document)
    queries = []
    for (concept, purpose), document in source.items():
        qid = f"FIXTURE-RQ3-{concept}-{purpose}"
        queries.append({"query_id": qid, "query": f"Synthetic holdout wording {qid}", "concept_id": concept,
                        "split": "test", "purpose": purpose, "target_skill_id": document["skill_ids"][0],
                        "intent_group": qid, "allowed_hint_level": 3, "grade_levels": document["grade_levels"],
                        "difficulty": document["difficulty"] or "introductory", "active_problem_id": qid,
                        "excluded_source_groups": [f"source-{qid}"], "excluded_family_ids": [f"family-{qid}"],
                        "excluded_lineage_ids": [f"lineage-{qid}"], "top_k": 5,
                        "expected_route": "retrieve", "content_status": "ready", "snapshot_id": documents["snapshot_id"]})
    candidates = make_workset(documents, queries)
    qrels = [{**row, "relevance": 2, "label_status": "two_independent_reviews_agreed"} for row in candidates]
    config = {"snapshot_id": documents["snapshot_id"], "embedding_profile_id": profile_id,
              "methods": ["metadata", "semantic"], "response_variants": ["full", "no_rag"], "cutoffs": [1, 3, 5],
              "relevance_threshold": 2, "ndcg_gain_by_grade": {"0": 0, "1": 1, "2": 3},
              "policy_version": "test-policy", "prompt_version": "test-prompt", "model_id": "fixture"}
    files = {"corpus.json": documents, "queries.json": queries, "qrels.json": qrels, "config.json": config}
    for slot in ("A", "B"):
        review = review_template("synthetic-tests-only", sha256(json_bytes(documents)), sha256(json_bytes(queries)),
                                 queries, qrels, [query["query_id"] for query in queries], slot)
        review.update(reviewer=f"Synthetic test {slot}", reviewed_at="2025-01-01T00:00:00+00:00")
        for query in review["queries"]:
            query.update(checked=True, query_accepted=True)
        files[f"review-{slot}.json"] = review
    return tmp_path, deepcopy(files)


def freeze(bundle):
    directory, files = bundle
    file_hashes = {}
    for name, data in files.items():
        locked = json_bytes(data)
        (directory / name).write_bytes(locked)
        file_hashes[name] = sha256(locked)
    manifest = json_bytes({"protocol_version": formal.PROTOCOL, "dataset_id": "synthetic-tests-only",
                           "corpus_source": "member2-v2", "files_sha256": file_hashes,
                           "dev_queries_sha256": {name: sha256((ROOT / name).read_bytes())
                                                  for name in formal.DEV_QUERIES}})
    (directory / "manifest.json").write_bytes(manifest)
    return directory, sha256(manifest)


def test_valid_bundle_checks_same_concepts_in_dev_without_scoring(bundle):
    result = formal.check_bundle(*freeze(bundle))
    assert result["concepts"] == 13
    assert result["queries"] == 39
    assert result["rankings_or_pair_scores_produced"] is False


def test_existing_dev_workset_cannot_be_used_as_formal():
    directory = (ROOT / formal.DEV_QUERIES[1]).parent
    with pytest.raises(ValueError, match="Unknown formal RQ3 protocol"):
        formal.check_bundle(directory, sha256((directory / "manifest.json").read_bytes()))


def test_manifest_and_bundle_hashes_are_enforced(bundle):
    path, manifest_hash = freeze(bundle)
    with pytest.raises(ValueError, match=r"Hash mismatch: manifest.json"):
        formal.check_bundle(path, "0" * 64)
    with (path / "config.json").open("ab") as file:
        file.write(b" ")
    with pytest.raises(ValueError, match=r"Hash mismatch: config.json"):
        formal.check_bundle(path, manifest_hash)


@pytest.mark.parametrize("file,key,value,message", [
    ("corpus.json", "snapshot_id", "KB-incorrect", "Corpus differs"),
    ("config.json", "embedding_profile_id", "other", "embedding profile mismatch"),
    ("config.json", "relevance_threshold", 1, "Invalid frozen relevance policy"),
    ("queries.json", "top_k", 3, "largest frozen cutoff"),
    ("queries.json", "active_problem_id", None, "active_problem_id"),
    ("qrels.json", "relevance", None, "Unknown labels"),
    ("qrels.json", "content_sha256", "0" * 64, "exact eligible content versions"),
    ("qrels.json", "relevance", 0, "differ from the independent review"),
    ("review-B.json", "reviewer", "synthetic TEST a", "different reviewers"),
])
def test_bad_data_fails_even_after_rehashing(bundle, file, key, value, message):
    payload = bundle[1][file]
    (payload[0] if isinstance(payload, list) else payload)[key] = value
    with pytest.raises(ValueError, match=message):
        formal.check_bundle(*freeze(bundle))


def test_dev_lineage_leak_is_detected_across_field_names(bundle):
    dev = formal.read_locked(ROOT / formal.DEV_QUERIES[1], sha256((ROOT / formal.DEV_QUERIES[1]).read_bytes()))
    query = bundle[1]["queries.json"][0]
    query["excluded_family_ids"] = [dev[0]["excluded_source_groups"][0].lower()]
    with pytest.raises(ValueError, match="Dev/test overlap"):
        formal.check_bundle(*freeze(bundle))


def test_reviewer_disagreement_requires_an_explicit_resolution(bundle):
    files = bundle[1]
    judgment = files["review-B.json"]["judgments"][0]
    judgment["relevance"] = 1
    with pytest.raises(ValueError, match="require documented adjudication"):
        formal.check_bundle(*freeze(bundle))
    files["adjudication.json"] = {"reviewer": "Synthetic adjudicator", "resolutions": [
        {"query_id": judgment["query_id"], "content_id": judgment["content_id"],
         "relevance": 2, "reason": "Fixture explanation"}]}
    assert formal.check_bundle(*freeze(bundle))["adjudicated"] == 1
