"""Conservative ASSISTments-to-Vietnamese BKT initialization artifacts.

This module reads only the raw ``skill`` column from the local ASSISTments
training archive. Student IDs are neither retained nor written to outputs.
"""
from __future__ import annotations

import argparse
import csv
import io
import json
import statistics
import zipfile
from pathlib import Path

from research.data.preprocess_assistments_2017 import ROOT, digest_file, pseudonym

DEFAULT_DATASET = ROOT / "data/ASSISTments Data Mining Competition Dataset-20260917T133524Z-1-001.zip"
DEFAULT_PARAMETERS = ROOT / "data/experiments/rq1a_kt_benchmark_report_artifacts/parameters.json"
DEFAULT_REGISTRY = ROOT / "content/curriculum/registry.v2.json"
DEFAULT_MAPPING = ROOT / "research/config/assistments_to_vietnamese_skills.v1.json"
DEFAULT_INITIALIZATION = ROOT / "content/bkt.vietnamese_init.v1.json"
PARAMETER_VERSION = "vn-init-1.0.0"
INTERIOR_MIN, INTERIOR_MAX = 0.010001, 0.489999
INITIAL_GUESS = 0.08

# A raw label is assigned only where its described skill has a defensible
# relationship to the registry objective. Broad labels are marked partial.
MAPPING_RULES = {
    "N01": ("integers", "partial", "Nhãn số nguyên bao quát phép tính có dấu nhưng không tách riêng cộng và trừ."),
    "N03": ("order-of-operations", "high", "Nhãn và mục tiêu đều kiểm tra thứ tự thực hiện phép tính."),
    "N04": ("fractions", "partial", "Nhãn phân số rộng; chỉ tham khảo cho giá trị và rút gọn, không suy rộng sang mọi phép tính."),
    "N05": ("comparing-fractions", "high", "Nhãn khớp trực tiếp việc so sánh phân số; khác biệt về cách dạy vẫn còn."),
    "N07": ("fraction-division", "partial", "Chỉ bao phủ phép chia phân số trong concept nhân và chia phân số."),
    "N08": ("equivalent-fractions-decimals-percents", "high", "Nhãn bao phủ biểu diễn tương đương giữa phân số, thập phân và phần trăm."),
    "N09": ("exponents", "partial", "Nhãn lũy thừa phù hợp một phần; không bảo đảm cùng độ phủ số mũ nguyên âm."),
    "N10": ("square-root", "high", "Nhãn căn bậc hai phù hợp với căn số học; điều kiện căn vẫn cần kiểm tra riêng."),
    "A01": ("substitution", "high", "Nhãn thay giá trị phù hợp trực tiếp với đánh giá biểu thức tại giá trị đã cho."),
    "A02": ("algebraic-manipulation", "partial", "Nhãn biến đổi đại số rộng, không chỉ riêng quy tắc phân phối."),
    "A03": ("making-sense-of-expressions-and-equations", "partial", "Nhãn bao quát biểu thức và phương trình, không cô lập thu gọn hạng tử đồng dạng."),
    "E01": ("equation-concept", "partial", "Nhãn khái niệm phương trình có liên quan nhưng không cô lập tính tương đương từng phép biến đổi."),
    "E02": ("equation-solving", "high", "Nhãn giải phương trình phù hợp với phương trình bậc nhất; vẫn khác định dạng trả lời ASSISTments."),
    "E03": ("interpreting-linear-equations", "partial", "Nhãn diễn giải phương trình tuyến tính liên quan nhưng không đo riêng bước lập mô hình từ lời văn."),
    "E10": ("inequality-solving", "high", "Nhãn khớp giải bất phương trình một ẩn; cần lưu ý quy ước hint của nguồn."),
    "F01": ("evaluating-functions", "partial", "Có tương đồng với tính giá trị hàm, nhưng không chuyển tham số sang taxonomy hàm THPT."),
    "F03": ("slope", "partial", "Nhãn hệ số góc liên quan một phần; không bao phủ đầy đủ hệ số tự do."),
    "F05": ("graph-shape", "partial", "Nhãn hình dạng đồ thị chỉ liên quan một phần, không đo riêng tọa độ đỉnh và trục đối xứng."),
}


def _read_skill_column(binary_stream, label: str) -> set[str]:
    skills = set()
    with io.TextIOWrapper(binary_stream, encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        if not reader.fieldnames or "skill" not in reader.fieldnames:
            raise ValueError(f"{label}: required skill column is missing")
        for row in reader:
            name = (row.get("skill") or "").strip()
            if name:
                skills.add(name)
    return skills


def extract_raw_skills(dataset_path: Path) -> set[str]:
    """Read unique skill labels from CSVs or nested training ZIPs in-place."""
    dataset_path = dataset_path.resolve()
    if dataset_path.is_dir():
        files = sorted(dataset_path.rglob("student_log_*.csv"))
        if not files:
            raise FileNotFoundError(f"No student_log_*.csv files found under {dataset_path}")
        skills = set()
        for path in files:
            with path.open("rb") as stream:
                skills.update(_read_skill_column(stream, path.name))
        return skills

    if dataset_path.suffix.lower() == ".csv":
        with dataset_path.open("rb") as stream:
            return _read_skill_column(stream, dataset_path.name)
    if not zipfile.is_zipfile(dataset_path):
        raise ValueError(f"Expected a CSV, ZIP archive, or extracted training directory: {dataset_path}")

    skills = set()
    with zipfile.ZipFile(dataset_path) as archive:
        members = archive.namelist()
        nested_archives = [name for name in members
                           if name.lower().endswith(".zip") and "training" in name.lower()]
        found_training_logs = False
        for nested_name in nested_archives:
            nested_bytes = io.BytesIO(archive.read(nested_name))
            with zipfile.ZipFile(nested_bytes) as nested:
                logs = [name for name in nested.namelist()
                        if Path(name).name.lower().startswith("student_log_")
                        and name.lower().endswith(".csv")]
                if logs:
                    found_training_logs = True
                    for member in logs:
                        with nested.open(member) as stream:
                            skills.update(_read_skill_column(stream, Path(member).name))
        if found_training_logs:
            return skills

        direct_logs = [name for name in members
                       if Path(name).name.lower().startswith("student_log_")
                       and name.lower().endswith(".csv")]
        if direct_logs:
            for member in direct_logs:
                with archive.open(member) as stream:
                    skills.update(_read_skill_column(stream, Path(member).name))
            return skills
    raise FileNotFoundError("No ASSISTments student_log_*.csv training files found in the archive")


def _registry_skills(registry: dict) -> list[dict]:
    concepts = registry.get("concepts")
    if not isinstance(concepts, list):
        raise ValueError("Curriculum registry has no concepts list")
    rows = []
    for concept in concepts:
        skills = concept.get("skills") or []
        if not skills or not skills[0].get("skill_id"):
            raise ValueError(f"Missing registry skill ID for {concept.get('concept_id')}")
        rows.append({
            "concept_id": concept["concept_id"],
            "vietnamese_skill_id": skills[0]["skill_id"],
            "title": concept["title"],
            "strand": concept["strand"],
            "objective": concept.get("objective", ""),
            "supported_forms": concept.get("supported_forms", []),
        })
    if len(rows) != 40 or len({row["concept_id"] for row in rows}) != 40:
        raise ValueError(f"Expected exactly 40 unique registry concepts, got {len(rows)}")
    return rows


def build_mapping(raw_skills: set[str], parameters: dict, registry: dict,
                  *, source_archive: str | None = None,
                  source_archive_sha256: str | None = None) -> dict:
    fitted = parameters.get("skills", {})
    raw_by_hash = {pseudonym("skill", raw): raw for raw in raw_skills}
    missing_hashes = set(fitted) - set(raw_by_hash)
    if missing_hashes:
        raise ValueError(f"{len(missing_hashes)} fitted skill hashes do not resolve to raw skill labels")
    if len(MAPPING_RULES) > 40:
        raise ValueError("Mapping rules exceed the 40-concept taxonomy")
    selected_raw_skills = [raw for raw, _, _ in MAPPING_RULES.values()]
    if len(selected_raw_skills) != len(set(selected_raw_skills)):
        raise ValueError("A source skill label cannot be assigned to multiple concepts in this mapping")

    rows = []
    for concept in _registry_skills(registry):
        concept_id = concept["concept_id"]
        rule = MAPPING_RULES.get(concept_id)
        if rule:
            raw_name, compatibility, rationale = rule
            if raw_name not in raw_skills:
                raise ValueError(f"Configured raw skill {raw_name!r} absent for {concept_id}")
            skill_hash = pseudonym("skill", raw_name)
            if skill_hash not in fitted:
                raise ValueError(f"Configured raw skill {raw_name!r} has no fitted parameter row")
            model = fitted[skill_hash]
            raw_value = raw_name
        else:
            compatibility = "none"
            raw_value = None
            skill_hash = None
            model = None
            rationale = (
                f"Không ghép ép cho {concept['title']}: các nhãn nguồn không đo trực tiếp dạng "
                "và điều kiện của concept này; dùng tham số pooled theo nhóm."
            )
        rows.append({
            "vietnamese_concept_id": concept_id,
            "vietnamese_skill_id": concept["vietnamese_skill_id"],
            "assistments_raw_skill": raw_value,
            "assistments_skill_hash": skill_hash,
            "assistments_parameter_source": model.get("source") if model else None,
            "compatibility": compatibility,
            "rationale": rationale,
        })

    return {
        "mapping_version": "assistments-to-vietnamese-skills-1.0.0",
        "source_protocol_version": parameters.get("protocol_version"),
        "source_archive": Path(source_archive).name if source_archive else None,
        "source_archive_sha256": source_archive_sha256,
        "raw_unique_skill_count": len(raw_skills),
        "fitted_skill_count": len(fitted),
        "raw_skills_matching_fitted_parameters": len(set(fitted) & set(raw_by_hash)),
        "unfitted_raw_skill_count": len(raw_skills) - len(set(fitted) & set(raw_by_hash)),
        "assistments_skill_inventory": [
            {"assistments_raw_skill": raw_by_hash[skill_hash],
             "assistments_skill_hash": skill_hash,
             "parameter_source": fitted[skill_hash].get("source")}
            for skill_hash in sorted(fitted)
        ],
        "compatibility_counts": {
            level: sum(row["compatibility"] == level for row in rows)
            for level in ("high", "partial", "none")
        },
        "privacy_note": "Contains unique skill labels and skill hashes only; no student IDs or row-level records.",
        "mappings": rows,
    }


def _interior(value: float) -> float:
    return min(INTERIOR_MAX, max(INTERIOR_MIN, float(value)))


def _initial_parameters(source: dict) -> dict:
    return {
        "prior": _interior(source["prior"]),
        "learn": _interior(source["learn"]),
        "guess": INITIAL_GUESS,
        "slip": _interior(source["slip"]),
        "forget": 0.0,
    }


def build_vietnamese_initialization(mapping: dict, parameters: dict) -> dict:
    fitted = parameters["skills"]
    pooled = parameters["pooled"]["parameters"]
    group_sources: dict[str, list[dict]] = {group: [] for group in "NAEF"}
    map_by_concept = {row["vietnamese_concept_id"]: row for row in mapping["mappings"]}
    for row in mapping["mappings"]:
        group = row["vietnamese_concept_id"][0]
        if row["compatibility"] not in {"high", "partial"} or not row["assistments_skill_hash"]:
            continue
        model = fitted[row["assistments_skill_hash"]]
        source_parameters = model.get("parameters", pooled)
        group_sources[group].append(source_parameters)

    defaults = {}
    for group, sources in group_sources.items():
        if sources:
            source = {
                key: statistics.median(float(item[key]) for item in sources)
                for key in ("prior", "learn", "slip")
            }
            basis = "median of compatible ASSISTments skill parameter rows in this group"
        else:
            source = {key: float(pooled[key]) for key in ("prior", "learn", "slip")}
            basis = "ASSISTments pooled train-only parameters; no compatible group mapping was available"
        defaults[group] = {
            "source": "default_pooled",
            "pool_basis": basis,
            "reference_skill_count": len(sources),
            "parameters": _initial_parameters(source),
        }

    skill_parameters = []
    for row in mapping["mappings"]:
        concept_id = row["vietnamese_concept_id"]
        group = concept_id[0]
        map_is_transferable = (row["compatibility"] in {"high", "partial"}
                               and row["assistments_skill_hash"] is not None
                               and group != "F")
        if map_is_transferable:
            source_model = fitted[row["assistments_skill_hash"]]
            source_parameters = source_model.get("parameters", pooled)
            selected_parameters = _initial_parameters(source_parameters)
            source = "assistments_mapped"
            basis = source_model.get("source", "pooled_train")
            rationale = row["rationale"]
        else:
            selected_parameters = defaults[group]["parameters"].copy()
            source = "default_pooled"
            basis = defaults[group]["pool_basis"]
            rationale = row["rationale"]
            if group == "F":
                rationale += " Tham số hàm số được pooled theo nhóm F, không chuyển trực tiếp từ benchmark nguồn."
        if not (0.01 < selected_parameters["guess"] < 0.49
                and selected_parameters["guess"] < 1 - selected_parameters["slip"]):
            raise ValueError(f"Invalid guess/slip constraint for {concept_id}")
        skill_parameters.append({
            "vietnamese_concept_id": concept_id,
            "vietnamese_skill_id": row["vietnamese_skill_id"],
            "source": source,
            "source_parameter_basis": basis,
            "assistments_raw_skill": row["assistments_raw_skill"],
            "compatibility": row["compatibility"],
            "parameters": selected_parameters,
            "rationale": rationale,
        })

    return {
        "parameter_version": PARAMETER_VERSION,
        "formula": "two_state_bkt_no_forgetting",
        "guess_policy": {
            "value": INITIAL_GUESS,
            "rationale": "Conservative initial guess for typed constructed-response steps; not empirically calibrated on Vietnamese learners.",
            "constraint": "0.01 < guess < 0.49 and guess < 1 - slip",
        },
        "source_mapping_version": mapping["mapping_version"],
        "default_pooled_by_group": defaults,
        "skills": skill_parameters,
        "limitations": [
            "Best-effort level-1 initialization based on semantic mapping to ASSISTments 2017 and assumptions for typed constructed-response work.",
            "No parameter has been calibrated or validated on real Vietnamese learner logs.",
            "ASSISTments responses, help policy, learner population, and skill definitions differ from this tutor; transfer is initialization only.",
            "Mapped prior, learn, and slip values are clamped to the open interval (0.01, 0.49); guess is set to 0.08 for every skill.",
            "All F01-F10 skills use group-F pooled parameters; special algebraic identities without a direct source label use group-A pooled parameters.",
            "The 40 skills remain separate concepts, but pooled initialization is not evidence of concept-specific mastery calibration.",
        ],
    }


def build_artifacts(dataset: Path = DEFAULT_DATASET,
                    parameter_path: Path = DEFAULT_PARAMETERS,
                    registry_path: Path = DEFAULT_REGISTRY,
                    mapping_path: Path = DEFAULT_MAPPING,
                    initialization_path: Path = DEFAULT_INITIALIZATION) -> tuple[dict, dict]:
    raw_skills = extract_raw_skills(dataset)
    parameters = json.loads(parameter_path.read_text(encoding="utf-8"))
    registry = json.loads(registry_path.read_text(encoding="utf-8"))
    digest = digest_file(dataset) if dataset.is_file() else None
    mapping = build_mapping(raw_skills, parameters, registry,
                            source_archive=str(dataset), source_archive_sha256=digest)
    mapping["parameter_artifact_sha256"] = digest_file(parameter_path)
    mapping["registry_sha256"] = digest_file(registry_path)
    initialization = build_vietnamese_initialization(mapping, parameters)
    mapping_path.parent.mkdir(parents=True, exist_ok=True)
    initialization_path.parent.mkdir(parents=True, exist_ok=True)
    mapping_path.write_text(json.dumps(mapping, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    initialization_path.write_text(json.dumps(initialization, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return mapping, initialization


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", type=Path, default=DEFAULT_DATASET)
    parser.add_argument("--parameters", type=Path, default=DEFAULT_PARAMETERS)
    parser.add_argument("--registry", type=Path, default=DEFAULT_REGISTRY)
    parser.add_argument("--mapping-output", type=Path, default=DEFAULT_MAPPING)
    parser.add_argument("--initialization-output", type=Path, default=DEFAULT_INITIALIZATION)
    args = parser.parse_args()
    mapping, initialization = build_artifacts(args.dataset, args.parameters, args.registry,
                                              args.mapping_output, args.initialization_output)
    print(json.dumps({
        "raw_unique_skill_count": mapping["raw_unique_skill_count"],
        "fitted_skill_count": mapping["fitted_skill_count"],
        "matched_raw_skill_count": mapping["raw_skills_matching_fitted_parameters"],
        "compatibility_counts": mapping["compatibility_counts"],
        "initialized_skills": len(initialization["skills"]),
        "initialization_sources": {
            source: sum(row["source"] == source for row in initialization["skills"])
            for source in ("assistments_mapped", "default_pooled")
        },
        "mapping_output": str(args.mapping_output),
        "initialization_output": str(args.initialization_output),
    }, indent=2))


if __name__ == "__main__":
    main()
