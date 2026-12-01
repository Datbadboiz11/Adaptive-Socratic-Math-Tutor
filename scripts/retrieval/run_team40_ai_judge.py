"""Re-score 40-concept retrieval and blinded Full/No-RAG pairs using a configured API."""
import argparse
from collections import Counter
import json
from pathlib import Path
import sys
from time import sleep

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "backend")]

from app.llm.client import LLMCallFailed, LLMDisabled
from app.member2_runtime import runtime_catalog
from research.llm_support import read_env, usage_summary
from research.retrieval.dataset import json_bytes, require, sha256, write_new_bundle
from research.retrieval.stage6.ai_judge import (
    PAIR_PROMPT, PROTOCOL, RELEVANCE_PROMPT, build_client, judge, paired_metrics, retrieval_metrics, validate_batch,
)
from research.retrieval.stage6.evaluation import validate_labels
from scripts.retrieval.prepare_team40_pairs import OUTPUT as PAIR_OUTPUT, PAIR_PROTOCOL, TEAM_RETRIEVAL

DEFAULT_OUTPUT = ROOT / "artifacts/rq3-team40-ai-judge"


def load_pinned(base, names):
    path = base / "manifest.json"
    raw = path.read_bytes()
    manifest = json.loads(raw)
    require(manifest["formal_test_ready"] is False, "Expected a dev run")
    inputs = {}
    for name in names:
        raw_file = (base / name).read_bytes()
        require(sha256(raw_file) == manifest["files_sha256"][name], f"Input hash mismatch: {name}")
        inputs[name] = json.loads(raw_file)
    return manifest, sha256(raw), inputs


def relevance_jobs(retrieval):
    corpus = {row["content_id"]: row for row in retrieval["corpus.json"]["documents"]}
    queries = retrieval["queries.json"]
    rows = retrieval["qrels.unjudged.json"]
    catalog = {item.public["problem_id"]: item.public["prompt"] for item in runtime_catalog().values()}
    validate_labels(queries, rows, unjudged=True)
    candidates, refs = {}, {}
    for index, row in enumerate(rows, 1):
        doc = corpus[row["content_id"]]
        require(doc["review"]["status"] == "human_approved" and doc["content_version"] == row["content_version"]
                and sha256(json_bytes(doc)) == row["content_sha256"], "Unapproved or stale judge candidate")
        item_id = f"J{index:04}"
        refs[item_id] = row
        candidates.setdefault(row["query_id"], []).append({"id": item_id, "purpose": doc["kind"],
                                                           "hint_level": doc["hint_level"], "text": doc["text"]})
    jobs = [{"request": row["query"], "active_problem": catalog[row["active_problem_id"]],
             "purpose": row["purpose"], "max_hint_level": row["allowed_hint_level"],
             "candidates": candidates[row["query_id"]]} for row in queries if row["query_id"] in candidates]
    return jobs, refs


def paired_jobs(packet, references, key):
    pairs = packet["pairs"]
    ids = {pair["pair_id"] for pair in pairs}
    require(len(pairs) == len(ids) == len(key) == 160 and ids == set(references) == {row["pair_id"] for row in key},
            "Incomplete paired input coverage")
    require(len({row["concept_id"] for row in key}) == 40 and all(set(row["configuration_by_label"]) == {"A", "B"}
            and set(row["configuration_by_label"].values()) == {"full", "no_rag"} for row in key), "Invalid paired key")
    jobs, identical = [], set()
    for pair in pairs:
        pid, responses = pair["pair_id"], pair["responses"]
        require(set(responses) == {"A", "B"}, "Missing blind response")
        if responses["A"] == responses["B"]:
            responses = {"A": responses["A"]}
            identical.add(pid)
        # Explicit fields keep configuration names, source receipts and learner identifiers out of the API request.
        jobs.append({"pair_id": pid, "problem": pair["prompt"], "learner_steps": pair["learner_steps"],
                     "request_action": pair["request_action"], "prior_hint_level": pair["prior_hint_level"],
                     "error_focus_applicable": pair["error_alignment_applicable"], "reference": references[pid],
                     "responses": responses})
    return jobs, identical


def check_batches(output, plan):
    plan_path = output / "plan.json"
    if plan_path.is_file():
        require(json.loads(plan_path.read_bytes()) == plan, "Resume must use the same inputs, model, prompts and batch size")
    else:
        write_new_bundle(output, {"plan.json": json_bytes(plan)})


def run_batches(output, plan, batches, client, delay):
    check_batches(output, plan)
    results = {"relevance": [], "pairs": []}
    usages = []
    for index, (kind, items) in enumerate(batches, 1):
        name = f"batches/{index:03}-{kind}.json"
        path = output / name
        fingerprint = sha256(json_bytes(items))
        field = "judgments" if kind == "relevance" else "ratings"
        if path.is_file():
            batch = json.loads(path.read_bytes())
            require(batch["input_sha256"] == fingerprint and batch["kind"] == kind, "Checkpoint input mismatch")
            rows = validate_batch(kind, items, {field: batch[field]})
        else:
            rows, usage = judge(client, kind, items)
            batch = {"kind": kind, "input_sha256": fingerprint, "usage": usage, field: rows}
            write_new_bundle(output, {name: json_bytes(batch)})
            print(f"Saved API batch {index}/{len(batches)} ({kind})", flush=True)
            if delay and index != len(batches):
                sleep(delay)
        results[kind].extend(rows)
        usages.append(batch["usage"])
    return results, usages


def publish(output, retrieval, pairs, refs, results, identical, usages, plan):
    labels = [{**refs[row["id"]], "relevance": row["relevance"], "reason": row["reason"],
               "label_status": "ai_judge_dev", "human_reviewed": False} for row in results["relevance"]]
    ratings = results["pairs"] + [{**row, "label": "B"} for row in results["pairs"] if row["pair_id"] in identical]
    key = pairs["paired-key.json"]
    configurations = {row["pair_id"]: row for row in key}
    ratings = [{**row, "concept_id": configurations[row["pair_id"]]["concept_id"],
                "configuration": configurations[row["pair_id"]]["configuration_by_label"][row["label"]]}
               for row in ratings]
    report = {"status": "ai_judge_dev_completed", "formal_test_ready": False, "method": "ai_judge_dev",
              "human_reviewed_judgments": 0, "plan": plan, "judgments": len(labels),
              "relevance_grade_counts": dict(Counter(row["relevance"] for row in labels)),
              "rankings": retrieval_metrics(retrieval["rankings.json"], labels),
              "paired_outputs": {**paired_metrics(key, ratings), "scenarios": len(key), "identical_responses": len(identical)},
              "usage": usage_summary(usages)}
    files = {"qrels.ai-dev.json": json_bytes(labels), "pair-ratings.ai-dev.json": json_bytes(ratings),
             "report.json": json_bytes(report), "report.md": markdown(report).encode("utf-8")}
    files["manifest.json"] = json_bytes({"status": report["status"], "formal_test_ready": False,
                                        "files_sha256": {name: sha256(value) for name, value in files.items()}})
    result = output / "result"
    for name, data in files.items():
        path = result / name
        if path.exists():
            require(path.read_bytes() == data, f"Existing result differs: {name}")
        else:
            write_new_bundle(result, {name: data})
    return report


def markdown(report):
    judge_plan = report["plan"]
    pairs = report["paired_outputs"]
    lines = ["# Chấm API trên bộ dev 40 concept", "",
             f"Model `{judge_plan['model']}` qua `{judge_plan['provider']}` đã chấm {report['judgments']} mục relevance và "
             f"{pairs['scenarios']} cặp phản hồi. {pairs['identical_responses']} cặp giống nhau dùng chung điểm.", "",
             "| Retrieval | Recall@1 | nDCG@1 | nDCG@3 |", "|---|---:|---:|---:|"]

    def format_score(value):
        return "N/A" if value is None else f"{value:.4f}"

    for mode in ("metadata", "semantic"):
        ranking = report["rankings"][mode]
        cells = [format_score(ranking[k][m]["mean"]) for k, m in (("1", "recall"), ("1", "ndcg"), ("3", "ndcg"))]
        lines.append("| " + " | ".join([mode, *cells]) + " |")
    lines += ["", "| Tiêu chí | Cặp áp dụng | Full | No-RAG |", "|---|---:|---:|---:|"]
    for criterion, figures in pairs["dimensions"].items():
        scores = figures["mean_by_configuration"]
        lines.append(f"| {criterion} | {figures['paired_scenarios']} | {format_score(scores['full'])} | "
                     f"{format_score(scores['no_rag'])} |")
    severe = pairs["severe_failures"]
    lines += ["", f"API gắn cờ lỗi toán nghiêm trọng hoặc tiết lộ đáp án cho {severe['full']} lượt Full "
              f"và {severe['no_rag']} lượt No-RAG.", "", "Mọi điểm trong báo cáo là nhãn AI trên dev. "
              "Bộ test chính thức và điểm người chấm có hồ sơ riêng.", ""]
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--provider", choices=("openai", "gemini"))
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--batch-size", type=int, choices=range(1, 13), default=8)
    parser.add_argument("--delay", type=float, default=0, help="Seconds between completed requests")
    parser.add_argument("--run", action="store_true", help="Send dev batches to the configured API")
    args = parser.parse_args()
    try:
        require(0 <= args.delay <= 60, "Delay must be between 0 and 60 seconds")
        bench, bench_hash, retrieval = load_pinned(TEAM_RETRIEVAL,
            ("corpus.json", "queries.json", "qrels.unjudged.json", "rankings.json"))
        paired, pair_hash, pairs = load_pinned(PAIR_OUTPUT,
            ("paired-blind.json", "paired-key.json", "private-judge-reference.json", "report.json"))
        require(paired["protocol"] == PAIR_PROTOCOL and paired["snapshot_id"] == bench["snapshot_id"]
                and pairs["report.json"]["retrieval_manifest_sha256"] == bench_hash,
                "Retrieval and pair runs must pin the same 40-concept snapshot")
        relevance, refs = relevance_jobs(retrieval)
        scoring, identical = paired_jobs(pairs["paired-blind.json"], pairs["private-judge-reference.json"], pairs["paired-key.json"])
        require(len(relevance) == 160 and len(refs) == 320, "Expected all 320 eligible relevance items")
        batches = [(kind, items[i:i + args.batch_size]) for kind, items in (("relevance", relevance), ("pairs", scoring))
                   for i in range(0, len(items), args.batch_size)]
        overview = {"concepts": 40, "relevance_items": len(refs), "pairs": len(scoring),
                    "identical_responses_scored_once": len(identical), "planned_calls": len(batches), "formal_test_ready": False}
        if not args.run:
            print(json.dumps({**overview, "status": "inputs_validated", "api_calls": 0}))
            return
        env = read_env()
        provider = args.provider or env.get("LLM_PROVIDER", "openai").strip().lower()
        require(provider in ("openai", "gemini"), "Choose --provider openai or gemini")
        client = build_client(env, provider)
        plan = {**overview, "protocol": PROTOCOL, "retrieval_manifest_sha256": bench_hash,
                "paired_manifest_sha256": pair_hash, "provider": provider, "model": client.model,
                "batch_size": args.batch_size, "relevance_prompt_sha256": sha256(RELEVANCE_PROMPT.encode()),
                "pairs_prompt_sha256": sha256(PAIR_PROMPT.encode())}
        print(json.dumps({**overview, "status": "running", "provider": provider, "model": client.model}), flush=True)
        results, usages = run_batches(args.output, plan, batches, client, args.delay)
        report = publish(args.output, retrieval, pairs, refs, results, identical, usages, plan)
        print(json.dumps({**overview, "status": report["status"], "output": str(args.output / "result")}))
    except (KeyError, OSError, ValueError, LLMDisabled, LLMCallFailed) as error:
        parser.exit(1, f"Team RQ3 judge stopped: {error}\n")


if __name__ == "__main__":
    main()
