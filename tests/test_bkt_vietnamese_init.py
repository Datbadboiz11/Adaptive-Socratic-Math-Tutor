"""Synthetic checks for Vietnamese BKT mapping and sensitivity helpers."""
import csv
import io
import json
import tempfile
import unittest
import zipfile
from pathlib import Path

from research.bkt.sensitivity_analysis import SCENARIOS, fixed_scenario_results, simulate
from research.bkt.vietnamese_mapping import (
    DEFAULT_REGISTRY,
    MAPPING_RULES,
    PARAMETER_VERSION,
    build_mapping,
    build_vietnamese_initialization,
    extract_raw_skills,
)
from research.data.preprocess_assistments_2017 import pseudonym


class VietnameseBKTInitializationTests(unittest.TestCase):
    @staticmethod
    def fake_parameters():
        skills = {}
        for raw_name, _, _ in MAPPING_RULES.values():
            skills[pseudonym("skill", raw_name)] = {
                "source": "skill_train_mle",
                "parameters": {"prior": .28, "learn": .12, "guess": .33, "slip": .18, "forget": 0.0},
            }
        return {
            "protocol_version": "synthetic-test-only",
            "skills": skills,
            "pooled": {"parameters": {"prior": .3, "learn": .1, "guess": .32, "slip": .2, "forget": 0.0}},
        }

    def test_archive_extractor_reads_only_unique_skill_labels(self):
        log = io.StringIO()
        writer = csv.writer(log)
        writer.writerow(("ITEST_id", "actionId", "skill"))
        writer.writerow(("secret-student-1", "action-1", "integers"))
        writer.writerow(("secret-student-2", "action-2", "integers"))
        writer.writerow(("secret-student-3", "action-3", "order-of-operations"))

        nested_bytes = io.BytesIO()
        with zipfile.ZipFile(nested_bytes, "w", zipfile.ZIP_DEFLATED) as nested:
            nested.writestr("student_log_1.csv", log.getvalue())
        with tempfile.TemporaryDirectory() as directory:
            archive_path = Path(directory) / "assistments.zip"
            with zipfile.ZipFile(archive_path, "w", zipfile.ZIP_DEFLATED) as outer:
                outer.writestr("Competition Training Set/training.zip", nested_bytes.getvalue())
            raw_skills = extract_raw_skills(archive_path)
        self.assertEqual(raw_skills, {"integers", "order-of-operations"})
        self.assertFalse(any("student" in label or "secret" in label for label in raw_skills))

    def test_mapping_resolves_registry_ids_and_only_fitted_raw_skill_hashes(self):
        raw_skills = {raw for raw, _, _ in MAPPING_RULES.values()} | {"pythagorean-theorem"}
        parameters = self.fake_parameters()
        registry = json.loads(DEFAULT_REGISTRY.read_text(encoding="utf-8"))
        mapping = build_mapping(raw_skills, parameters, registry)
        rows = mapping["mappings"]
        self.assertEqual(len(rows), 40)
        self.assertEqual(len({row["vietnamese_skill_id"] for row in rows}), 40)
        self.assertEqual(mapping["raw_skills_matching_fitted_parameters"], len(MAPPING_RULES))
        self.assertEqual(len(mapping["assistments_skill_inventory"]), len(MAPPING_RULES))
        self.assertIsNone(next(row for row in rows if row["vietnamese_concept_id"] == "A06")["assistments_raw_skill"])
        self.assertEqual(next(row for row in rows if row["vietnamese_concept_id"] == "N03")["compatibility"], "high")
        self.assertNotIn("secret-student", json.dumps(mapping))
        self.assertTrue(all(row["assistments_skill_hash"] is None or
                            row["assistments_skill_hash"] in parameters["skills"] for row in rows))

    def test_initialization_uses_group_pool_for_f_and_special_identities(self):
        raw_skills = {raw for raw, _, _ in MAPPING_RULES.values()}
        parameters = self.fake_parameters()
        registry = json.loads(DEFAULT_REGISTRY.read_text(encoding="utf-8"))
        mapping = build_mapping(raw_skills, parameters, registry)
        initialization = build_vietnamese_initialization(mapping, parameters)
        self.assertEqual(initialization["parameter_version"], PARAMETER_VERSION)
        self.assertEqual(len(initialization["skills"]), 40)
        self.assertEqual(set(initialization["default_pooled_by_group"]), set("NAEF"))
        for row in initialization["skills"]:
            params = row["parameters"]
            for key in ("prior", "learn", "guess", "slip"):
                self.assertGreater(params[key], .01)
                self.assertLess(params[key], .49)
            self.assertLess(params["guess"], 1 - params["slip"])
            self.assertAlmostEqual(params["guess"], .08)
            if row["vietnamese_concept_id"].startswith("F"):
                self.assertEqual(row["source"], "default_pooled")
        for concept_id in ("A05", "A06", "A08", "F09", "F10"):
            row = next(item for item in initialization["skills"]
                       if item["vietnamese_concept_id"] == concept_id)
            self.assertEqual(row["source"], "default_pooled")
        self.assertIn("No parameter has been calibrated", " ".join(initialization["limitations"]))

    def test_sensitivity_scenarios_track_mastery_after_each_observation(self):
        parameters = {"prior": .2, "learn": .1, "guess": .08, "slip": .1}
        simulated = simulate(parameters["prior"], SCENARIOS["all_correct_5"], parameters)
        self.assertEqual(len(simulated["trajectory"]), 5)
        self.assertTrue(all(0 <= value <= 1 for value in simulated["trajectory"]))

        raw_skills = {raw for raw, _, _ in MAPPING_RULES.values()}
        artifact = self.fake_parameters()
        registry = json.loads(DEFAULT_REGISTRY.read_text(encoding="utf-8"))
        mapping = build_mapping(raw_skills, artifact, registry)
        initialization = build_vietnamese_initialization(mapping, artifact)
        result = fixed_scenario_results(
            {**parameters, "parameter_version": "g2-bootstrap-1.0.0"}, artifact, initialization
        )
        self.assertEqual(set(result), set(SCENARIOS))
        self.assertEqual(len(result["alternating"]["models"]["g2-bootstrap-1.0.0"]["trajectory_by_step"]), 5)
        self.assertEqual(set(result["wrong_then_3_correct"]["models"]["vn-init-1.0.0"]), set("NAEF"))


if __name__ == "__main__":
    unittest.main()
