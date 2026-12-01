"""Evaluate metadata and semantic retrieval on the reviewed 40-concept team KB."""
import argparse
from collections import Counter
import csv
from importlib.metadata import version
import json
from pathlib import Path
import sys
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "backend")]

from app.db import connect
from app.embeddings import LocalEmbedder
from app.kb_projection import load_example_publications, load_profile, load_source, project
from app.kb_sync import sync_projection
from app.retrieval import KBRetriever
from research.retrieval.dataset import (
    audit_splits, blocking_reasons, json_bytes, make_workset, require, review_template, sha256, write_new_bundle,
)
from research.retrieval.stage6.evaluation import grouped_summaries, paired_cluster_intervals, ranking_errors, validate_labels
from scripts.checks.check_stage3_kb import isolated_acceptance_schema, make_request
from scripts.kb.build_member2_stage3_assets import scope_fields
from scripts.retrieval.run_member2_stage6 import run_retrieval

INTENTS = ROOT / "research/retrieval/dev/team40-intents.v1.tsv"
APPROVED_MANIFEST = ROOT / "content/kb/team-approved-v1/manifest.json"
DATASET = "team40-retrieval-dev-v1"
CONFIG = {"methods": ["metadata", "semantic"], "cutoffs": [1, 3, 5], "top_k": 5, "warm_repeats": 0,
          "seed": 20261201, "bootstrap_samples": 1000, "relevance_threshold": 2,
          "ndcg_gain_by_grade": {"0": 0, "1": 1, "2": 3}, "source": "team-v1"}


def load_intents():
    with INTENTS.open(encoding="utf-8", newline="") as stream:
        items = list(csv.DictReader(stream, delimiter="\t"))
    intents = {row["concept_id"]: row for row in items}
    require(len(intents) == len(items) == 40, "Expected 40 distinct intent rows")
    require(all(all(row[field].strip() and not row[field].startswith("+") for field in ("hint_2", "hint_3", "example"))
                for row in items), "Each intent must have Vietnamese text for both hints and the example")
    return intents


def build_workset(projection, bank, intents):
    documents = [chunk.model_dump(mode="json") for chunk in projection.chunks]
    corpus = {"snapshot_id": projection.snapshot_id, "content_version": projection.registry.content_version,
              "documents": documents}
    packs = {pack.concept_id: pack for pack in bank.packs}
    concepts = {concept.concept_id: concept for concept in projection.registry.concepts}
    require(set(packs) == set(concepts) == set(intents) and len(packs) == 40 and len(documents) == 280,
            "Expected the full approved 40-concept KB")
    queries, targets = [], {}

    for index, (cid, concept) in enumerate(sorted(concepts.items())):
        pack = packs[cid]
        active = pack.problems[0]
        topic = concept.title.lower()

        def query(suffix, wording, purpose, level, active_problem, route="retrieve"):
            qid = f"TEAM40-{cid}-{suffix}"
            return {"query_id": qid, "query": wording, **scope_fields(pack, concept, active_problem),
                    "purpose": purpose, "allowed_hint_level": level, "top_k": CONFIG["top_k"],
                    "intent_group": qid, "split": "dev", "content_status": "ready", "review_status": "pending",
                    "snapshot_id": projection.snapshot_id, "expected_route": route}

        items = [
            (query("EXPLAIN", f"Em muốn hiểu nguyên tắc và điều kiện khi học phần {topic}.", "explanation", 0, active),
             f"{cid}-explanation"),
            (query("HINT-2", intents[cid]["hint_2"], "hint", 2, active), f"{cid}-hint-2"),
            (query("HINT-3", intents[cid]["hint_3"], "hint", 3, active), f"{cid}-hint-3"),
        ]
        examples = [doc for doc in documents if doc["concept_id"] == cid and doc["kind"] == "example"]
        # Cycle through the three example families so ID order does not pick every intended target.
        example_case = sorted(pack.examples, key=lambda case: case.case_id)[index % 3]
        target = next(doc for doc in examples if doc["problem_id"] == example_case.case_id)
        scopes = (query("EXAMPLE", intents[cid]["example"], "example", 3, problem) for problem in pack.problems)
        eligible_scopes = [candidate for candidate in scopes if not blocking_reasons(target, candidate)]
        require(eligible_scopes, f"No exercise in a different family for {cid}")
        items.append((eligible_scopes[-1 if index % 2 else 0], target["content_id"]))

        empty = query("EMPTY", f"Em cần ví dụ về {topic}, thuộc một họ ngoài danh sách đã loại.",
                      "example", 3, active, route="empty")
        empty.update(excluded_source_groups=sorted({active.source_group, *(doc["source_group"] for doc in examples)}),
                     excluded_family_ids=sorted({active.family_id, *(doc["family_id"] for doc in examples)}),
                     excluded_lineage_ids=sorted({active.family_id, active.source_group,
                                                 *(key for doc in examples for key in doc["lineage_ids"])}))
        items.append((empty, None))

        for row, content_id in items:
            queries.append(row)
            targets[row["query_id"]] = content_id

    audit_splits(queries)
    unjudged = make_workset(corpus, queries)
    for row in queries:
        target = targets[row["query_id"]]
        if target is not None:
            require(target in row["eligible_candidate_ids"], f"Benchmark target outside scope: {row['query_id']}")
    dev_labels = [{**row, "relevance": 2 if row["content_id"] == targets[row["query_id"]] else 1,
                   "label_status": "synthetic_dev_target_from_intent_not_human_reviewed"} for row in unjudged]
    validate_labels(queries, dev_labels, unjudged=False)
    return corpus, queries, unjudged, dev_labels, targets


def direct_lookup_checks(queries, targets, projection, embedder):
    retriever = KBRetriever(embedder)
    chunks = {chunk.content_id: chunk for chunk in projection.chunks}
    rows = []
    for query in queries:
        qid = query["query_id"]
        if not qid.endswith(("-EXPLAIN", "-HINT-2")):
            continue
        target = chunks[targets[qid]]
        before = embedder.calls
        result = retriever.retrieve(make_request(projection, query, "direct", {
            "content_id": target.content_id, "content_version": target.content_version}))
        require(result.chunks == [target] and embedder.calls == before, f"Invalid direct lookup: {qid}")
        rows.append({"query_id": qid, "content_id": target.content_id, "content_version": target.content_version,
                     "embedding_texts_computed": 0})
    return rows


def markdown(report):
    lines = ["# Retrieval trên 40 concept — kết quả dev", "",
             f"Snapshot `{report['snapshot_id']}` gồm 280 đoạn đã duyệt. "
             "Bộ 200 truy vấn gồm 40 giải thích, 80 hint, 40 ví dụ và 40 ca loại hết ứng viên. "
             "Đích ví dụ luân phiên qua ba vị trí trong pack để giảm ảnh hưởng của thứ tự ID.", "",
             "Đích theo thiết kế nhận grade 2. Ứng viên khác qua bộ lọc cùng mục đích nhận grade 1. "
             "Đây là nhãn dev tất định và các trường hợp chưa qua chấm độc lập.", "",
             "| Cách lấy | Recall@1 | nDCG@1 | nDCG@3 | Recall@5 | Trả rỗng đúng | p95 retrieval (ms) |",
             "|---|---:|---:|---:|---:|---:|---:|"]
    for group in report["retrieval"]:
        summary = group["summary"]
        cutoffs = summary["cutoffs"]
        metrics = [cutoffs[k][m]["mean"] for k, m in (("1", "recall"), ("1", "ndcg"), ("3", "ndcg"), ("5", "recall"))]
        values = " | ".join(f"{value:.4f}" for value in metrics)
        empty = summary["empty_controls"]
        lines.append(f"| {group['method']} | {values} | {empty['returned_empty']}/{empty['requests']} | "
                     f"{summary['wall_ms']['p95']:.2f} |")
    lines += ["", "| Mục đích | Số truy vấn có đích | Recall@1 metadata | Recall@1 semantic | nDCG@1 metadata | nDCG@1 semantic |",
              "|---|---:|---:|---:|---:|---:|"]
    methods = {group["method"]: group["by_purpose"] for group in report["retrieval"]}
    for purpose in ("explanation", "hint", "example"):
        metrics = [methods[m][purpose]["cutoffs"]["1"] for m in ("metadata", "semantic")]
        values = [item[metric]["mean"] for metric in ("recall", "ndcg") for item in metrics]
        lines.append(f"| {purpose} | {metrics[0]['recall']['defined_queries']} | "
                     + " | ".join(f"{value:.4f}" for value in values) + " |")
    interval = report["paired_cluster_intervals"]["ndcg@1"]
    low, high = interval["ci95"]
    lines += ["", f"Chênh lệch nDCG@1 semantic so với metadata là {interval['semantic_minus_metadata']:+.4f}. "
              f"Khoảng bootstrap dev 95% theo 40 concept là [{low:+.4f}, {high:+.4f}].", "",
              f"Đã đối chiếu {len(report['direct_lookup_probes'])} lượt lấy ID trực tiếp. "
              "Các lượt này gọi embedding 0 lần và nằm ngoài bảng điểm semantic.", "",
              "Latency đo tuần tự trên PostgreSQL/pgvector local có ghi trace. Model đã được nạp trước. "
              "Recall@5 đạt trần khi mỗi query có tối đa 3 ứng viên. Chất lượng hint còn cần test và chấm cặp độc lập.", "",
              "Xem [JSON kết quả](report.json) để tra từng concept, [lỗi xếp hạng](ranking-errors.json) để rà các ca trượt "
              "và [manifest](manifest.json) để kiểm hash. Hai phiếu review trống dùng [qrels chưa chấm](qrels.unjudged.json).", ""]
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model-dir", type=Path)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--audit-only", action="store_true")
    args = parser.parse_args()
    if not args.audit_only and (args.model_dir is None or args.output is None):
        parser.error("--model-dir and --output are required for a real run")
    profile = load_profile()
    registry, bank, origin = load_source(CONFIG["source"])
    projection = project(registry, bank, profile, origin=origin, examples=load_example_publications(CONFIG["source"]))
    projection.validate()
    approved = json.loads(APPROVED_MANIFEST.read_bytes())
    require(not projection.blocked and projection.snapshot_id == approved["snapshot_id"], "Approved KB snapshot drift")
    corpus, queries, unjudged, dev_labels, targets = build_workset(projection, bank, load_intents())
    if args.audit_only:
        print(json.dumps({"status": "inputs_validated", "concepts": 40, "chunks": 280, "queries": len(queries),
                          "judgments": len(unjudged), "human_reviewed_judgments": 0, "formal_test_ready": False}))
        return

    require(not args.output.exists(), "Choose a new result directory")
    source_paths = [Path(__file__), INTENTS, APPROVED_MANIFEST,
                    *(ROOT / name for name in approved["source_file_sha256"]),
                    *(ROOT / name for name in ("backend/app/retrieval.py", "backend/app/embeddings.py",
                                              "backend/app/kb_projection.py", "research/retrieval/dataset.py",
                                              "research/retrieval/metrics.py", "research/retrieval/stage6/evaluation.py",
                                              "scripts/checks/check_stage3_kb.py", "scripts/kb/build_member2_stage3_assets.py",
                                              "scripts/retrieval/run_member2_stage6.py"))]
    source_hashes = {path.relative_to(ROOT).as_posix(): sha256(path.read_bytes()) for path in source_paths}
    run_id = uuid4().hex[:12]
    labels = validate_labels(queries, dev_labels, unjudged=False)
    embedder = LocalEmbedder(profile, args.model_dir)
    with isolated_acceptance_schema(run_id) as isolation:
        initial_sync = sync_projection(projection, embedder, activate=True)
        repeat_sync = sync_projection(projection, embedder, activate=True)
        require(repeat_sync["computed_embeddings"] == 0, "Repeat sync recomputed embeddings")
        print(f"Published {len(projection.chunks)} chunks in the isolated schema", flush=True)
        direct = direct_lookup_checks(queries, targets, projection, embedder)
        rows, _ = run_retrieval([{"name": DATASET, "queries": queries, "labels": labels}],
                                projection, embedder, CONFIG, lambda event: print(json.dumps(event), flush=True))
        with connect() as connection:
            postgres = connection.execute("SELECT current_setting('server_version') AS version").fetchone()["version"]
            pgvector = connection.execute("SELECT extversion FROM pg_extension WHERE extname='vector'").fetchone()["extversion"]
    require(all(sha256((ROOT / path).read_bytes()) == digest for path, digest in source_hashes.items()),
            "Inputs changed during the run")
    report = {"status": "dev_evaluation_completed", "dataset_id": DATASET, "run_id": run_id,
              "formal_test_ready": False, "snapshot_id": projection.snapshot_id, "concept_count": len(registry.concepts),
              "query_count": len(queries), "query_routes": dict(Counter(q["expected_route"] for q in queries)),
              "human_reviewed_judgments": 0, "model_api_calls": 0,
              "local_embedding_texts_computed": embedder.calls, "direct_lookup_probes": direct,
              "embedding_profile_id": profile.profile_id, "sync": {"first": initial_sync, "repeat": repeat_sync},
              "isolation": isolation, "environment": {"postgres": postgres, "pgvector": pgvector,
                                                         **{package: version(package) for package in profile.runtime_versions}},
              "retrieval": grouped_summaries(rows),
              "paired_cluster_intervals": paired_cluster_intervals(rows, CONFIG["bootstrap_samples"], CONFIG["seed"])}
    files = {"corpus.json": json_bytes(corpus), "queries.json": json_bytes(queries), "qrels.dev.json": json_bytes(dev_labels),
             "qrels.unjudged.json": json_bytes(unjudged), "config.json": json_bytes(CONFIG), "report.json": json_bytes(report),
             "report.md": markdown(report).encode("utf-8"), "rankings.json": json_bytes(rows),
             "ranking-errors.json": json_bytes(ranking_errors(rows, queries, labels))}
    for slot in ("A", "B"):
        files[f"review-{slot}.template.json"] = json_bytes(review_template(
            DATASET, sha256(files["corpus.json"]), sha256(files["queries.json"]), queries, unjudged, targets, slot))
    files["manifest.json"] = json_bytes({"dataset_id": DATASET, "run_id": run_id, "snapshot_id": projection.snapshot_id,
                                        "formal_test_ready": False, "source_sha256": source_hashes,
                                        "files_sha256": {name: sha256(data) for name, data in files.items()}})
    write_new_bundle(args.output, files)
    print(json.dumps({"status": report["status"], "output": str(args.output), "concepts": 40, "queries": len(queries),
                      "formal_test_ready": False}), flush=True)


if __name__ == "__main__":
    main()
