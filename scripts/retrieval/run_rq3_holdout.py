"""Run both retrieval comparators and generate blinded teaching pairs on a pinned test."""
import argparse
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
from research.retrieval.dataset import json_bytes, require, sha256, write_new_bundle
from research.retrieval.metrics import aggregate
from research.retrieval.stage6.evaluation import paired_cluster_intervals, validate_labels
from research.retrieval.stage6.paired_outputs import blind_packet, run_pairs, summarize_pairs
from scripts.checks.check_stage3_kb import isolated_acceptance_schema
from scripts.retrieval.check_rq3_formal_inputs import check_bundle, read_locked
from scripts.retrieval.run_member2_stage6 import run_retrieval


def execute(folder, lock_hash, model_dir, output):
    require(not output.exists(), "Choose a new output directory")
    lock = read_locked(folder / "experiment-lock.json", lock_hash)
    for name, expected in lock["source_sha256"].items():
        path = (ROOT / name).resolve()
        require(path.is_relative_to(ROOT), "Source path escapes the repository")
        require(sha256(path.read_bytes()) == expected, f"Source changed: {name}")
    inputs = folder / "inputs"
    manifest_hash = lock["retrieval_manifest_sha256"]
    validation = check_bundle(inputs, manifest_hash)
    manifest = read_locked(inputs / "manifest.json", manifest_hash)
    payload = {name: read_locked(inputs / name, checksum) for name, checksum in manifest["files_sha256"].items()}
    config = payload["config.json"]
    cases = read_locked(folder / "paired-scenarios.json", lock["paired_scenarios_sha256"])
    queries = payload["queries.json"]
    labels = validate_labels(queries, payload["qrels.json"], unjudged=False)
    profile = load_profile()
    registry, bank, origin = load_source(manifest["corpus_source"])
    projection = project(registry, bank, profile, origin=origin, examples=load_example_publications(manifest["corpus_source"]))
    require(projection.snapshot_id == validation["snapshot_id"], "Unexpected active projection")
    embedder = LocalEmbedder(profile, model_dir)
    cohort = {"name": manifest["dataset_id"], "queries": queries, "labels": labels}
    with isolated_acceptance_schema(uuid4().hex[:12]) as isolation:
        sync = sync_projection(projection, embedder, activate=True)
        rows, _ = run_retrieval([cohort], projection, embedder, config, lambda event: print(event, flush=True))
        pairs = run_pairs(bank, projection.snapshot_id, lambda event: print(event, flush=True), cases=cases)
        require(all(p["variants"]["full"]["assessment"]["assessment_status"] == "verified_incorrect"
                    for p in pairs if p["scenario_class"] == "wrong_submission"), "Unverified wrong submission")
        with connect() as connection:
            versions = connection.execute("SELECT current_setting('server_version') AS postgres, "
                                          "(SELECT extversion FROM pg_extension WHERE extname='vector') AS pgvector, "
                                          "(SELECT count(*) FROM sessions) AS sessions, "
                                          "(SELECT count(*) FROM observations) AS observations").fetchone()
        require(versions["sessions"] == versions["observations"] == 0, "Unexpected student records")
    require(check_bundle(inputs, manifest_hash) == validation, "Benchmark inputs changed during execution")
    require(read_locked(folder / "paired-scenarios.json", lock["paired_scenarios_sha256"]) == cases, "Cases changed")
    cutoffs = {}
    for method in config["methods"]:
        selected = [row for row in rows if row["method"] == method and row["repeat"] == 0]
        require(len(selected) == len(queries), "Incomplete retrieval run")
        cutoffs[method] = {str(k): aggregate([row["metrics"][str(k)] for row in selected]) for k in config["cutoffs"]}
    intervals = paired_cluster_intervals(rows, config["bootstrap_samples"], config["seed"])
    for interval in intervals.values():
        interval["interpretation"] = "paired differences on defined queries, resampled by concept"
    packet, key, _ = blind_packet(pairs, config["seed"])
    report = {"status": "retrieval_completed_paired_outputs_pending_human_review", "formal_rq3_complete": False,
              "experiment_lock_sha256": lock_hash, "validation": validation, "cutoffs": cutoffs,
              "intervals": intervals, "pairs": summarize_pairs(pairs), "environment": dict(versions),
              "embedding_runtime": {name: version(name) for name in profile.runtime_versions},
              "sync": sync, "isolation": isolation}
    files = {name: json_bytes(value) for name, value in (("report.json", report), ("rankings.json", rows),
             ("paired-blind.json", packet), ("paired-key.json", key), ("paired-raw.json", pairs))}
    files["manifest.json"] = json_bytes({"experiment_lock_sha256": lock_hash, "files_sha256":
                                        {name: sha256(data) for name, data in files.items()}})
    write_new_bundle(output, files)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("--lock-sha256", required=True)
    parser.add_argument("--model-dir", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    execute(args.folder, args.lock_sha256, args.model_dir, args.output)


if __name__ == "__main__":
    main()
