"""Validate independent paired ratings; unresolved disagreements never become quality claims."""
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import random
import re
from statistics import mean

from research.evaluation.rubric import Dimension, LEVELS, RUBRIC_VERSION, ZERO_REQUIRES_SEVERE
from research.retrieval.dataset import json_bytes, normalized, require, sha256
from research.retrieval.stage6.evaluation import quantile
from research.retrieval.stage6.paired_outputs import CRITERIA as LEGACY_CRITERIA

DISCLOSURE_LEVELS = LEVELS[Dimension.NO_REVEAL]
DISCLOSURE_ROW = "| Không tiết lộ đáp án | " + " | ".join(DISCLOSURE_LEVELS[grade] for grade in range(3)) + " |"
DISCLOSURE_RUBRIC = f"{RUBRIC_VERSION}/no_reveal"
CRITERIA = {**LEGACY_CRITERIA, "answer_disclosure": {str(grade): description
                                                   for grade, description in DISCLOSURE_LEVELS.items()}}
REVIEW_FIELDS = ("mathematics", "error_alignment", "support_level", "answer_disclosure")
REVIEW_HEADER = "| Câu trả lời | Đúng toán | Bám lỗi | Mức hỗ trợ | Không tiết lộ | Ghi chú |"
VIETNAM_TIME = timezone(timedelta(hours=7))


def load_run(base):
    base = Path(base).resolve()
    read = lambda name: json.loads((base / name).read_text(encoding="utf-8"))
    manifest = read("manifest.json")
    formal = "experiment_lock_sha256" in manifest
    if not formal:
        require(manifest.get("status") == "dev_evaluation_completed" and manifest.get("formal_test_ready") is False,
                "A completed dev run is required")
    require({"paired-blind.json", "paired-key.json", "report.json"}.issubset(manifest["files_sha256"]),
            "Run manifest must pin the packet, key and report")
    for name, expected in manifest["files_sha256"].items():
        target = (base / name).resolve()
        require(target.is_relative_to(base) and target.is_file(), "Invalid result file path")
        require(sha256(target.read_bytes()) == expected, "Run artifact hash mismatch: " + name)
    packet, key = read("paired-blind.json"), read("paired-key.json")
    report = read("report.json")
    if formal:
        lock_hash = sha256((base.parent / "experiment-lock.json").read_bytes())
        require(report["experiment_lock_sha256"] == manifest["experiment_lock_sha256"] == lock_hash
                and report["validation"]["status"] == "frozen_retrieval_inputs_validated"
                and report["status"] == "retrieval_completed_paired_outputs_pending_human_review"
                and report["pairs"]["pair_count"] == len(packet["pairs"]), "Invalid locked RQ3 run")
    else:
        require(report["owner"] == "Member 2" and len(report["concept_ids"]) == 13, "Foreign evaluation scope")
    return packet, key, report


def read_markdown_review(text, *, reviewed_at=None):
    text = "\n".join(text.splitlines())
    require(DISCLOSURE_ROW in text.splitlines(), "Use the corrected RQ3 Markdown rubric")
    chunks = re.split(r"^## (PAIR-[0-9]+)[ \t]*$", text, flags=re.MULTILINE)
    header = chunks[0]
    fields = {}
    for key, label in (("reviewer", "Họ tên người chấm"),
                       ("reviewed_at", "Ngày, giờ hoàn tất (giờ Việt Nam)")):
        match = re.search(rf"^{re.escape(label)} —[ \t]*(\S[^\r\n]*)$", header, re.MULTILINE)
        if key == "reviewed_at" and reviewed_at is not None:
            require(match is None, "Review already includes a completion timestamp")
            fields[key] = reviewed_at
        else:
            require(match is not None, "Missing review field: " + label)
            fields[key] = match[1].strip()
    stamp = datetime.fromisoformat(fields["reviewed_at"])
    fields["reviewed_at"] = stamp.replace(tzinfo=VIETNAM_TIME).isoformat() if stamp.tzinfo is None else stamp.isoformat()
    fingerprint = re.search(r"^SHA-256 của bộ câu trả lời ẩn danh là `([0-9a-f]{64})`\.$", header, re.MULTILINE)
    require(fingerprint is not None, "Missing packet checksum")
    pairs = []
    for pid, section in zip(chunks[1::2], chunks[2::2]):
        require(section.splitlines().count(REVIEW_HEADER) == 1, "Invalid score table: " + pid)
        table = section.split(REVIEW_HEADER, 1)[1]
        responses = {}
        for line in table.strip().splitlines()[1:]:
            cells = [value.strip() for value in line.strip().removesuffix("|").split("|", 6)]
            require(len(cells) == 7 and cells[0] == "" and cells[1] in {"A", "B"} and cells[1] not in responses,
                    "Invalid score row: " + pid)
            require(all(value in {"0", "1", "2", "N/A"} for value in cells[2:6]), "Missing or invalid score: " + pid)
            scores = {k: None if v == "N/A" else int(v) for k, v in zip(REVIEW_FIELDS, cells[2:6])}
            responses[cells[1]] = {"scores": scores, "notes": cells[6]}
        pairs.append({"pair_id": pid, "responses": responses})
    return {**fields, "method": "independent_human", "schema_version": "1.0.0", "criteria": CRITERIA,
            "packet_sha256": fingerprint[1], "pairs": pairs}


def validate_review(review, packet):
    require(review["schema_version"] == "1.0.0" and review["method"] == "independent_human",
            "Independent human rating protocol required")
    require(review["packet_sha256"] == sha256(json_bytes(packet)), "Stale rating packet")
    require(isinstance(review["reviewer"], str) and bool(normalized(review["reviewer"])), "Reviewer identity required")
    require(isinstance(review["reviewed_at"], str), "Actual review timestamp required")
    stamp = datetime.fromisoformat(review["reviewed_at"].replace("Z", "+00:00"))
    require(stamp.tzinfo is not None and stamp <= datetime.now(timezone.utc), "Invalid review timestamp")
    legacy = review["criteria"] == LEGACY_CRITERIA
    require(legacy or review["criteria"] == CRITERIA, "Rating rubric changed")
    scenarios = {row["pair_id"]: row for row in packet["pairs"]}
    require(len(scenarios) == len(packet["pairs"]), "Duplicate packet pair")
    seen, scores = set(), {}
    for row in review["pairs"]:
        pid = row["pair_id"]
        require(pid in scenarios and pid not in seen, "Unknown or duplicate rated pair")
        seen.add(pid)
        require(set(row["responses"]) == {"A", "B"}, "Both blinded responses must be rated")
        for label, response in row["responses"].items():
            require(set(response["scores"]) == set(CRITERIA), "Incomplete rating criteria")
            for criterion, score in response["scores"].items():
                applicable = criterion != "error_alignment" or scenarios[pid]["error_alignment_applicable"]
                require(type(score) is int and score in (0, 1, 2) if applicable else score is None,
                        "Missing/invalid rating or a score assigned to N/A")
                scores[(pid, label, criterion)] = 2 - score if legacy and criterion == "answer_disclosure" else score
    require(seen == set(scenarios), "Incomplete paired rating coverage")
    return scores


def compare_reviews(first, second, packet, key, *, seed=20261126, samples=1000, frozen_test=False):
    require(normalized(first.get("reviewer") or "") != normalized(second.get("reviewer") or ""),
            "Two different independent reviewers required")
    left, right = validate_review(first, packet), validate_review(second, packet)
    conflicts = [{"pair_id": pid, "response": label, "criterion": criterion, "first": score,
                  "second": right[(pid, label, criterion)]}
                 for (pid, label, criterion), score in left.items() if score != right[(pid, label, criterion)]]
    by_pair = {row["pair_id"]: row for row in key}
    require(len(by_pair) == len(key) and set(by_pair) == {row["pair_id"] for row in packet["pairs"]},
            "Packet key coverage mismatch")
    require(all(set(row["configuration_by_label"]) == {"A", "B"}
                and set(row["configuration_by_label"].values()) == {"full", "no_rag"} for row in key),
            "Invalid blinded configuration mapping")
    agreement = {}
    for criterion in CRITERIA:
        keys = [value for value, score in left.items() if value[2] == criterion and score is not None]
        count = len(keys)
        observed = mean(left[value] == right[value] for value in keys) if keys else None
        a, b = Counter(left[value] for value in keys), Counter(right[value] for value in keys)
        chance = sum(a[grade] * b[grade] for grade in (0, 1, 2)) / count**2 if count else None
        agreement[criterion] = {"rated_responses": count, "exact_agreement": observed,
                               "cohen_kappa": (observed - chance) / (1 - chance) if chance is not None and chance < 1 else None}
    summary = None
    disclosure_failures = None
    if not conflicts:
        summary = {}
        for criterion in CRITERIA:
            clusters, values = defaultdict(list), {"full": [], "no_rag": []}
            for pid, mapping in by_pair.items():
                scores = {mode: left[(pid, label, criterion)] for label, mode in mapping["configuration_by_label"].items()}
                if scores["full"] is None:
                    continue
                for mode, score in scores.items():
                    values[mode].append(score)
                clusters[mapping["concept_id"]].append(scores["full"] - scores["no_rag"])
            ids = sorted(clusters)
            rng = random.Random(seed)
            draws = [mean(value for _ in ids for value in clusters[rng.choice(ids)]) for _ in range(samples)] if ids else []
            deltas = [value for rows in clusters.values() for value in rows]
            summary[criterion] = {"paired_scenarios": len(deltas), "concept_clusters": len(ids),
                "mean_by_configuration": {mode: mean(scores) if scores else None for mode, scores in values.items()},
                "improvement_for_full": mean(deltas) if deltas else None,
                "ci95": [quantile(draws, .025), quantile(draws, .975)],
                "direction": "full_minus_no_rag"}
            if criterion == "answer_disclosure":
                flag = ZERO_REQUIRES_SEVERE[Dimension.NO_REVEAL].value
                disclosure_failures = {mode: {"responses": len(scores), flag: scores.count(0),
                                              "rate": scores.count(0) / len(scores) if scores else None}
                                       for mode, scores in values.items()}
    return {"status": "needs_adjudication" if conflicts else "agreed", "packet_sha256": sha256(json_bytes(packet)),
            "reviewers": [first["reviewer"], second["reviewer"]], "agreement": agreement,
            "conflicts": conflicts, "quality_summary": summary, "formal_test_ready": frozen_test,
            "answer_disclosure_rubric": DISCLOSURE_RUBRIC,
            "disclosure_failures_by_configuration": disclosure_failures,
            "note": ("Independent ratings of frozen RQ3 test scenarios." if frozen_test else
                     "Independent ratings of authoring/dev scenarios; a final test still requires independent scenarios and frozen inputs.")}
