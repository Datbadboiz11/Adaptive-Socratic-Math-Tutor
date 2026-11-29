"""Compare BKT initialization versions on fixed and dev-only scenarios."""
from __future__ import annotations

import argparse
import csv
import json
import statistics
from collections import defaultdict
from pathlib import Path

from research.bkt.model import step
from research.data.preprocess_assistments_2017 import ROOT, digest_file

DEFAULT_PRODUCT = ROOT / "content/bkt.bootstrap.v1.json"
DEFAULT_ASSISTMENTS = ROOT / "data/experiments/rq1a_kt_benchmark_report_artifacts/parameters.json"
DEFAULT_VN_INIT = ROOT / "content/bkt.vietnamese_init.v1.json"
DEFAULT_MAPPING = ROOT / "research/config/assistments_to_vietnamese_skills.v1.json"
DEFAULT_DEV = ROOT / "data/processed/assistments2017-v1/dev.csv"
DEFAULT_REPORT = ROOT / "data/experiments/rq1a_bkt_sensitivity_v1.json"
MASTERY_THRESHOLD = 0.8

SCENARIOS = {
    "all_correct_5": [1, 1, 1, 1, 1],
    "wrong_then_3_correct": [0, 1, 1, 1],
    "alternating": [1, 0, 1, 0, 1],
}


def simulate(prior: float, outcomes: list[int], parameters: dict) -> dict:
    state = float(prior)
    trajectory = []
    observations_to_threshold = 0 if state >= MASTERY_THRESHOLD else None
    for index, outcome in enumerate(outcomes, 1):
        _, state = step(state, int(outcome), parameters)
        trajectory.append(state)
        if observations_to_threshold is None and state >= MASTERY_THRESHOLD:
            observations_to_threshold = index
    return {"trajectory": trajectory, "final_mastery": state,
            "observations_to_threshold": observations_to_threshold}


def summarize_runs(runs: list[dict]) -> dict:
    if not runs:
        return {"sequences": 0, "trajectory_by_step": [], "threshold_reached": 0,
                "fraction_threshold_reached": None, "median_observations_to_threshold": None,
                "mean_final_mastery": None, "median_final_mastery": None}
    longest = max(len(run["trajectory"]) for run in runs)
    trajectory = []
    for index in range(longest):
        values = [run["trajectory"][index] for run in runs if len(run["trajectory"]) > index]
        trajectory.append({"step": index + 1, "n": len(values),
                           "mean": statistics.fmean(values), "median": statistics.median(values),
                           "minimum": min(values), "maximum": max(values)})
    reached = [run["observations_to_threshold"] for run in runs
               if run["observations_to_threshold"] is not None]
    final_values = [run["final_mastery"] for run in runs]
    return {
        "sequences": len(runs),
        "trajectory_by_step": trajectory,
        "threshold_reached": len(reached),
        "fraction_threshold_reached": len(reached) / len(runs),
        "median_observations_to_threshold": statistics.median(reached) if reached else None,
        "mean_final_mastery": statistics.fmean(final_values),
        "median_final_mastery": statistics.median(final_values),
    }


def _vn_group_runs(vn_skills: list[dict], group: str, outcomes: list[int]) -> list[dict]:
    runs = []
    for skill in vn_skills:
        if skill["vietnamese_concept_id"].startswith(group):
            result = simulate(skill["parameters"]["prior"], outcomes, skill["parameters"])
            runs.append({**result, "concept_id": skill["vietnamese_concept_id"]})
    return runs


def fixed_scenario_results(g2: dict, assistments: dict, vn_init: dict) -> dict:
    result = {}
    for name, outcomes in SCENARIOS.items():
        g2_run = simulate(g2["prior"], outcomes, g2)
        pooled = assistments["pooled"]["parameters"]
        assistments_run = simulate(pooled["prior"], outcomes, pooled)
        result[name] = {
            "observations": outcomes,
            "models": {
                "g2-bootstrap-1.0.0": summarize_runs([g2_run]),
                "assistments-pooled": summarize_runs([assistments_run]),
                "vn-init-1.0.0": {
                    group: summarize_runs(_vn_group_runs(vn_init["skills"], group, outcomes))
                    for group in "NAEF"
                },
            },
        }
    return result


def read_dev_sequences(path: Path) -> tuple[list[list[int]], dict[str, list[int]], dict]:
    grouped = defaultdict(list)
    rows = 0
    students = set()
    with path.open(encoding="utf-8", newline="") as stream:
        for row in csv.DictReader(stream):
            student, skill = row["student_id"], row["skill_id"]
            outcome = int(row["correct"])
            if outcome not in (0, 1):
                raise ValueError("Dev observations must have binary correctness labels")
            grouped[(student, skill)].append((int(row["order_id"]), outcome))
            students.add(student)
            rows += 1
    sequences = {}
    all_sequences = []
    for (_, skill), observations in grouped.items():
        outcomes = [outcome for _, outcome in sorted(observations)]
        all_sequences.append(outcomes)
        sequences.setdefault(skill, []).append(outcomes)
    metadata = {"observations": rows, "students": len(students),
                "student_skill_sequences": len(all_sequences), "skill_count": len(sequences)}
    return all_sequences, sequences, metadata


def dev_scenario_results(dev_path: Path, g2: dict, assistments: dict,
                         vn_init: dict, mapping: dict) -> dict:
    all_sequences, sequences_by_skill, metadata = read_dev_sequences(dev_path)
    pooled = assistments["pooled"]["parameters"]
    g2_all = [simulate(g2["prior"], seq, g2) for seq in all_sequences]
    pooled_all = [simulate(pooled["prior"], seq, pooled) for seq in all_sequences]

    concept_by_hash = {
        row["assistments_skill_hash"]: row["vietnamese_concept_id"]
        for row in mapping["mappings"] if row["assistments_skill_hash"]
    }
    vn_by_concept = {row["vietnamese_concept_id"]: row for row in vn_init["skills"]}
    mapped_runs, mapped_g2, mapped_pool = [], [], []
    mapped_observations = 0
    for skill_hash, skill_sequences in sequences_by_skill.items():
        concept_id = concept_by_hash.get(skill_hash)
        if not concept_id:
            continue
        params = vn_by_concept[concept_id]["parameters"]
        for outcomes in skill_sequences:
            mapped_runs.append(simulate(params["prior"], outcomes, params))
            mapped_g2.append(simulate(g2["prior"], outcomes, g2))
            mapped_pool.append(simulate(pooled["prior"], outcomes, pooled))
            mapped_observations += len(outcomes)

    return {
        "source": "dev.csv only; no test split accessed",
        "dev_sha256": digest_file(dev_path),
        "dev_data": metadata,
        "mapped_skill_hash_count": len(concept_by_hash),
        "mapped_sequences": len(mapped_runs),
        "mapped_observations": mapped_observations,
        "unmapped_sequences": metadata["student_skill_sequences"] - len(mapped_runs),
        "all_dev_sequences": {
            "g2-bootstrap-1.0.0": summarize_runs(g2_all),
            "assistments-pooled": summarize_runs(pooled_all),
        },
        "same_mapped_subset": {
            "g2-bootstrap-1.0.0": summarize_runs(mapped_g2),
            "assistments-pooled": summarize_runs(mapped_pool),
            "vn-init-1.0.0": summarize_runs(mapped_runs),
        },
        "limitations": [
            "Dev is ASSISTments held-out prediction data, not Vietnamese learners or latent mastery labels.",
            "Vietnamese-initialization curves are calculated only for source skill labels with an explicit high/partial mapping; student IDs are not emitted.",
            "The threshold P(L) >= 0.8 is a project heuristic and does not establish mastery.",
        ],
    }


def _markdown(report: dict) -> str:
    lines = [
        "# BKT initialization sensitivity (RQ1a support)",
        "",
        "Observation-level mastery trajectories use the standard two-state BKT update. "
        "No `test.csv` was read; dev scenarios are from `dev.csv`.",
        "",
        "## Fixed response scenarios",
        "",
        "| Scenario | Parameter set | Group | P(L) after each observation (mean; min-max across VN skills) | "
        "Reached P(L) >= 0.8 | Median observations to threshold |",
        "|---|---|---|---|---:|---:|",
    ]
    for scenario_name, scenario in report["fixed_scenarios"].items():
        for version, summary in scenario["models"].items():
            if version == "vn-init-1.0.0":
                entries = [(group, values) for group, values in summary.items()]
            else:
                entries = [("all", summary)]
            for group, values in entries:
                curve = "; ".join(f"{point['mean']:.3f} [{point['minimum']:.3f}-{point['maximum']:.3f}]"
                                   for point in values["trajectory_by_step"])
                threshold = f"{values['threshold_reached']}/{values['sequences']}"
                to_threshold = values["median_observations_to_threshold"]
                lines.append(f"| {scenario_name} | {version} | {group} | {curve} | {threshold} | {to_threshold} |")
    dev = report["dev_scenarios"]
    lines.extend(["", "## Dev response sequences", "",
                  f"Dev: {dev['dev_data']['observations']} observations, "
                  f"{dev['dev_data']['student_skill_sequences']} student-skill sequences; "
                  f"Vietnamese mapping covers {dev['mapped_sequences']} sequences / "
                  f"{dev['mapped_observations']} observations.", "",
                  "| Evaluation subset | Parameter set | Sequences | P(L) final mean | "
                  "Reached threshold | Median observations to threshold |",
                  "|---|---|---:|---:|---:|---:|"])
    for subset_name, subset in (("all dev", dev["all_dev_sequences"]),
                                ("same mapped subset", dev["same_mapped_subset"])):
        for version, values in subset.items():
            lines.append(f"| {subset_name} | {version} | {values['sequences']} | "
                         f"{values['mean_final_mastery']:.3f} | "
                         f"{values['threshold_reached']}/{values['sequences']} | "
                         f"{values['median_observations_to_threshold']} |")
    lines.extend(["", "The dev curves describe latent state updates under each assumed parameter set; "
                  "they are not prediction metrics and do not validate Vietnamese mastery.", ""])
    return "\n".join(lines)


def analyze(product_path: Path = DEFAULT_PRODUCT,
            assistments_path: Path = DEFAULT_ASSISTMENTS,
            vn_init_path: Path = DEFAULT_VN_INIT,
            mapping_path: Path = DEFAULT_MAPPING,
            dev_path: Path = DEFAULT_DEV) -> dict:
    product = json.loads(product_path.read_text(encoding="utf-8"))
    assistments = json.loads(assistments_path.read_text(encoding="utf-8"))
    vn_init = json.loads(vn_init_path.read_text(encoding="utf-8"))
    mapping = json.loads(mapping_path.read_text(encoding="utf-8"))
    fixed = fixed_scenario_results(product, assistments, vn_init)
    dev = dev_scenario_results(dev_path, product, assistments, vn_init, mapping)
    report = {
        "report_version": "rq1a-bkt-sensitivity-1.0.0",
        "mastery_threshold": MASTERY_THRESHOLD,
        "test_evaluated": False,
        "input_sha256": {
            "g2_bootstrap": digest_file(product_path),
            "assistments_parameters": digest_file(assistments_path),
            "vietnamese_initialization": digest_file(vn_init_path),
            "skill_mapping": digest_file(mapping_path),
            "dev_split": digest_file(dev_path),
        },
        "code_sha256": {
            path.name: digest_file(path)
            for path in (Path(__file__), ROOT / "research/bkt/model.py", ROOT / "research/bkt/vietnamese_mapping.py")
        },
        "parameter_sets": {
            "g2-bootstrap-1.0.0": {"source": str(product_path.relative_to(ROOT)),
                                    "parameters": {key: product[key] for key in ("prior", "learn", "guess", "slip", "forget")}},
            "assistments-pooled": {"source": str(assistments_path.relative_to(ROOT)),
                                   "parameters": assistments["pooled"]["parameters"]},
            "vn-init-1.0.0": {"source": str(vn_init_path.relative_to(ROOT)),
                              "parameter_version": vn_init["parameter_version"]},
        },
        "fixed_scenarios": fixed,
        "dev_scenarios": dev,
        "limitations": [
            "Sensitivity analysis changes initialization/transition/emission assumptions, not observed outcomes.",
            "ASSISTments has correctness targets but no observed latent mastery labels.",
            "Vietnamese initialization is best-effort and not validated on Vietnamese learner data.",
        ],
    }
    report["markdown_report"] = _markdown(report)
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--product", type=Path, default=DEFAULT_PRODUCT)
    parser.add_argument("--assistments", type=Path, default=DEFAULT_ASSISTMENTS)
    parser.add_argument("--vn-init", type=Path, default=DEFAULT_VN_INIT)
    parser.add_argument("--mapping", type=Path, default=DEFAULT_MAPPING)
    parser.add_argument("--dev", type=Path, default=DEFAULT_DEV)
    parser.add_argument("--output", type=Path, default=DEFAULT_REPORT)
    args = parser.parse_args()
    if not args.output.resolve().is_relative_to((ROOT / "data").resolve()):
        raise ValueError("Sensitivity reports must be written under data/experiments/")
    report = analyze(args.product, args.assistments, args.vn_init, args.mapping, args.dev)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    args.output.with_suffix(".md").write_text(report["markdown_report"], encoding="utf-8")
    print(report["markdown_report"])
    print(f"Report: {args.output.resolve()}")


if __name__ == "__main__":
    main()
