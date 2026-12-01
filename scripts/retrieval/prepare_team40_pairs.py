"""Prepare blinded Full/No-RAG pairs on the 40-concept reviewed teaching graph."""
import argparse
from collections import Counter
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
from app.member2_runtime import runtime_catalog
from research.retrieval.dataset import json_bytes, require, sha256, write_new_bundle
from research.retrieval.stage6.paired_outputs import blind_packet, run_pairs, scenarios, summarize_pairs
from scripts.checks.check_stage3_kb import isolated_acceptance_schema

OUTPUT = ROOT / "docs/implementation/member2/part6/team40-pairs-dev-2026-12-01"
TEAM_RETRIEVAL = ROOT / "docs/implementation/member2/part6/team40-dev-2026-12-01"
PAIR_PROTOCOL = "team40-controlled-teaching-dev-v1"
SEED = 20261201


def representative_cases(bank, snapshot_id, catalog):
    selected = {}
    for case in scenarios(bank, snapshot_id, catalog=catalog, prefix="TEAM40PAIR"):
        action = case["common_state"]["action"]
        if action != "request_hint" or case["scenario_id"].endswith("-hint-2"):
            selected.setdefault((case["concept_id"], action), case)
    require(len(selected) == 160 and set(Counter(concept for concept, _ in selected).values()) == {4},
            "Expected one hint, explanation, example and wrong submission per concept")
    return list(selected.values())


def make_packet(pairs, cases, bank):
    packet, key, _ = blind_packet(pairs, SEED)
    by_case = {case["scenario_id"]: case for case in cases}
    problems = {problem.case_id: problem for pack in bank.packs for problem in pack.problems}
    references = {}
    for row in key:
        state = by_case[row["scenario_id"]]["common_state"]
        problem = problems[state["teaching"]["problem_id"]]
        references[row["pair_id"]] = {"answer": problem.reference_answer, "steps": problem.reference_steps}
    return packet, key, references


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model-dir", type=Path, required=True)
    parser.add_argument("--output", type=Path, default=OUTPUT)
    args = parser.parse_args()
    require(not args.output.exists(), "Choose a new pair packet directory")

    registry, bank, origin = load_source("team-v1")
    profile = load_profile()
    projection = project(registry, bank, profile, origin=origin, examples=load_example_publications("team-v1"))
    retrieval_manifest = (TEAM_RETRIEVAL / "manifest.json").read_bytes()
    require(not projection.blocked and projection.snapshot_id == json.loads(retrieval_manifest)["snapshot_id"],
            "Pair packet must use the same approved snapshot as the 40-concept retrieval run")
    cases = representative_cases(bank, projection.snapshot_id, runtime_catalog())
    with isolated_acceptance_schema(uuid4().hex[:12]) as isolation:
        sync_projection(projection, LocalEmbedder(profile, args.model_dir), activate=True)
        print("KB snapshot ready for 160 controlled pairs", flush=True)
        pairs = run_pairs(bank, projection.snapshot_id, lambda event: print(json.dumps(event), flush=True), cases=cases)
        with connect() as connection:
            counts = connection.execute("SELECT (SELECT count(*) FROM sessions) AS sessions, "
                                        "(SELECT count(*) FROM observations) AS observations").fetchone()
        require(counts == {"sessions": 0, "observations": 0}, "Pair run wrote learner data")
    require(all(row["variants"]["full"]["assessment"]["assessment_status"] == "verified_incorrect"
                for row in pairs if row["scenario_class"] == "wrong_submission"), "A wrong submission was not verified")
    packet, key, references = make_packet(pairs, cases, bank)
    report = {**summarize_pairs(pairs), "protocol": PAIR_PROTOCOL, "status": "dev_pairs_ready",
              "snapshot_id": projection.snapshot_id, "agent_mode": "controlled_rule_policy_without_agent_context",
              "retrieval_manifest_sha256": sha256(retrieval_manifest), "isolation": isolation,
              "formal_test_ready": False}
    files = {"paired-blind.json": json_bytes(packet), "paired-key.json": json_bytes(key),
             "private-judge-reference.json": json_bytes(references), "paired-raw.json": json_bytes(pairs),
             "report.json": json_bytes(report)}
    files["manifest.json"] = json_bytes({"protocol": PAIR_PROTOCOL, "snapshot_id": projection.snapshot_id,
                                        "formal_test_ready": False,
                                        "files_sha256": {name: sha256(value) for name, value in files.items()}})
    write_new_bundle(args.output, files)
    print(json.dumps({"status": report["status"], "pairs": len(pairs), "concepts": report["concept_count"],
                      "identical_messages": report["identical_messages"], "output": str(args.output)}), flush=True)


if __name__ == "__main__":
    main()
