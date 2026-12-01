"""Check a frozen RQ3 retrieval test bundle before running any experiment."""
import argparse
from collections import Counter
import json
from pathlib import Path
import sys
from uuid import UUID

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "backend")]

from app.kb_contracts import KBScope
from app.kb_projection import load_example_publications, load_profile, load_source, project
from app.member2_contracts import RetrievalQuery
from research.retrieval.dataset import compare_reviews, json_bytes, make_workset, normalized, require, sha256
from research.retrieval.stage6.evaluation import validate_labels

PROTOCOL = "rq3-formal-retrieval-1.0.0"
DEV_QUERIES = (
    "research/retrieval/dev/member2-13.v1/queries.json",
    "research/retrieval/stage5/member2-13.v1/queries.json",
    "docs/implementation/member2/part6/team40-dev-2026-12-01/queries.json",
)
REQUIRED_FILES = {"corpus.json", "queries.json", "qrels.json", "config.json", "review-A.json", "review-B.json"}
ADJUDICATION = "adjudication.json"
LINEAGE_FIELDS = ("excluded_family_ids", "excluded_source_groups", "excluded_lineage_ids")


def read_locked(path, expected):
    data = path.read_bytes()
    require(sha256(data) == expected, f"Hash mismatch: {path.name}")
    return json.loads(data)


def approved_corpus(source):
    require(source in {"team-v1", "member2-v2"}, "Unknown approved KB source")
    registry, bank, origin = load_source(source)
    projection = project(registry, bank, load_profile(), origin=origin, examples=load_example_publications(source))
    projection.validate()
    require(not projection.blocked, "Approved corpus contains blocked content")
    return ({"snapshot_id": projection.snapshot_id, "content_version": registry.content_version,
             "documents": [chunk.model_dump(mode="json") for chunk in projection.chunks]},
            projection.profile.profile_id)


def check_config(config, snapshot_id, profile_id):
    require(config["snapshot_id"] == snapshot_id and config["embedding_profile_id"] == profile_id,
            "Config snapshot or embedding profile mismatch")
    require(config["methods"] == ["metadata", "semantic"] and config["response_variants"] == ["full", "no_rag"],
            "Missing RQ3 comparators")
    cutoffs = config["cutoffs"]
    require(isinstance(cutoffs, list) and cutoffs and all(type(k) is int and k > 0 for k in cutoffs)
            and cutoffs == sorted(set(cutoffs)), "Invalid frozen cutoffs")
    require(type(config["relevance_threshold"]) is int and config["relevance_threshold"] == 2
            and config["ndcg_gain_by_grade"] == {"0": 0, "1": 1, "2": 3}, "Invalid frozen relevance policy")
    for field in ("policy_version", "model_id", "prompt_version"):
        require(isinstance(config[field], str) and config[field].strip(), f"Missing pinned {field}")


def check_query_scope(query, top_k):
    request = RetrievalQuery(query=query["query"], concept_id=query["concept_id"],
                             target_skill_id=query["target_skill_id"], purpose=query["purpose"], top_k=query["top_k"])
    require(request.top_k == top_k, "Query top_k must match the largest frozen cutoff")
    audit_id = UUID(int=0)
    KBScope(session_id=audit_id, opportunity_id=audit_id, kb_snapshot_version=query["snapshot_id"],
            allowed_targets=[{"concept_id": request.concept_id, "skill_id": request.target_skill_id}],
            allowed_hint_level=query["allowed_hint_level"], active_problem_id=query["active_problem_id"],
            grade_levels=query["grade_levels"], difficulty=query["difficulty"],
            **{field: query[field] for field in LINEAGE_FIELDS})


def query_groups(query):
    groups = {("query_id", normalized(query["query_id"])), ("text", normalized(query["query"]))}
    for field in ("intent_group", "active_problem_id"):
        if query.get(field):
            groups.add((field, normalized(query[field])))
    groups.update(("lineage", normalized(value)) for field in LINEAGE_FIELDS for value in query[field])
    return groups


def check_holdout(test, dev):
    dev_groups = {group for query in dev for group in query_groups(query)}
    seen_ids = set()
    for query in test:
        qid = normalized(query["query_id"])
        require(qid and qid not in seen_ids, f"Duplicate or empty test query ID: {qid}")
        seen_ids.add(qid)
        require(query["split"] == "test" and query["content_status"] == "ready", f"Unfrozen test query: {qid}")
        require(bool(normalized(query["intent_group"])), f"Missing intent group: {qid}")
        require(not query.get("active_problem_id") or all(query[field] for field in LINEAGE_FIELDS),
                f"An active exercise requires family/source/lineage exclusions: {qid}")
        overlap = sorted(query_groups(query) & dev_groups)
        require(not overlap, f"Dev/test overlap for {qid}: {overlap[:3]}")


def reviewed_labels(locked, manifest, queries, candidates):
    first, second = locked["review-A.json"], locked["review-B.json"]
    require((first["slot"], second["slot"]) == ("A", "B"), "Expected review slots A and B")
    review = compare_reviews(first, second, manifest, queries, candidates)
    require(review["reviewed_queries"] == len(queries), "Every test query must be reviewed twice")
    labels = {(row["query_id"], row["content_id"]): row["relevance"] for row in first["judgments"]}
    conflicts = {(row["query_id"], row["content_id"]) for row in review["conflicts"]}
    adjudication = locked.get(ADJUDICATION)
    if conflicts:
        require(isinstance(adjudication, dict) and bool(normalized(adjudication["reviewer"])),
                "Conflicts require documented adjudication")
        decisions = adjudication["resolutions"]
        resolved = {(row["query_id"], row["content_id"]): row for row in decisions}
        require(set(resolved) == conflicts and len(resolved) == len(decisions), "Adjudication must match every conflict")
        for key, row in resolved.items():
            grade = row["relevance"]
            require(type(grade) is int and grade in (0, 1, 2) and bool(normalized(row["reason"])),
                    "Each resolution needs a valid grade and explanation")
            labels[key] = grade
    else:
        require(adjudication is None, "Adjudication supplied for a bundle with no conflicts")
    return labels, review


def check_bundle(bundle, manifest_sha256, root=ROOT):
    bundle = Path(bundle).resolve()
    manifest = read_locked(bundle / "manifest.json", manifest_sha256)
    require(isinstance(manifest, dict) and manifest.get("protocol_version") == PROTOCOL,
            "Unknown formal RQ3 protocol")
    files = manifest["files_sha256"]
    require(set(files) in (REQUIRED_FILES, REQUIRED_FILES | {ADJUDICATION}), "Unexpected or missing locked files")
    locked = {}
    for name, expected in files.items():
        path = (bundle / name).resolve()
        require(path.is_relative_to(bundle), f"Locked file escapes bundle: {name}")
        locked[name] = read_locked(path, expected)

    dev_sources = manifest["dev_queries_sha256"]
    require(set(DEV_QUERIES).issubset(dev_sources), "All existing RQ3 dev query sets must be pinned")
    dev_queries = []
    for name, expected in dev_sources.items():
        path = (root / name).resolve()
        require(path.is_relative_to(root.resolve()), f"Dev reference escapes repository: {name}")
        dev_queries.extend(read_locked(path, expected))

    source = manifest["corpus_source"]
    expected_corpus, profile_id = approved_corpus(source)
    corpus = locked["corpus.json"]
    require(corpus == expected_corpus, "Corpus differs from the approved snapshot projection")
    config = locked["config.json"]
    check_config(config, corpus["snapshot_id"], profile_id)
    queries = locked["queries.json"]
    require({query["concept_id"] for query in queries} == {doc["concept_id"] for doc in corpus["documents"]},
            "Test queries must cover the selected corpus concepts")
    require({query["purpose"] for query in queries if query["expected_route"] == "retrieve"}
            == {"explanation", "hint", "example"}, "Test must include each ranking purpose")
    check_holdout(queries, dev_queries)
    for query in queries:
        if query["expected_route"] in ("retrieve", "empty"):
            check_query_scope(query, config["cutoffs"][-1])
    original = json_bytes(queries)
    candidates = make_workset(corpus, queries)
    require(json_bytes(queries) == original, "Candidate sets must match the locked query scopes")
    require(all(query["eligible_candidate_ids"] for query in queries if query["expected_route"] == "retrieve"),
            "Test queries without candidates must use the corresponding control route")

    qrels = locked["qrels.json"]
    validate_labels(queries, qrels, unjudged=False)
    labels, review = reviewed_labels(locked, manifest, queries, candidates)
    for row in qrels:
        require(row["relevance"] == labels[row["query_id"], row["content_id"]],
                "Final qrels differ from the independent review or adjudication")
    metadata = {(row["query_id"], row["content_id"]): (row["content_version"], row["content_sha256"]) for row in qrels}
    require(all(metadata[row["query_id"], row["content_id"]] == (row["content_version"], row["content_sha256"])
                for row in candidates), "Qrels must pin exact eligible content versions and hashes")

    return {"status": "frozen_retrieval_inputs_validated", "dataset_id": manifest["dataset_id"],
            "manifest_sha256": manifest_sha256, "snapshot_id": corpus["snapshot_id"], "corpus_source": source,
            "concepts": len({query["concept_id"] for query in queries}), "queries": len(queries), "qrels": len(qrels),
            "routes": dict(Counter(query["expected_route"] for query in queries)),
            "adjudicated": len(review["conflicts"]), "rankings_or_pair_scores_produced": False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("bundle", type=Path)
    parser.add_argument("--manifest-sha256", required=True, help="Digest recorded when the test protocol was frozen")
    args = parser.parse_args()
    try:
        report = check_bundle(args.bundle, args.manifest_sha256.lower())
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as error:
        parser.exit(1, f"RQ3 input check failed: {error}\n")
    print(json.dumps(report, ensure_ascii=False, sort_keys=True))


if __name__ == "__main__":
    main()
