"""Offline regressions for the 40-concept dev query generation and label roles."""
from collections import Counter, defaultdict
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from scripts.retrieval import run_team40_dev as runner


def test_approved_team_workset_has_equal_concept_coverage_and_separate_unjudged_rows():
    registry, bank, origin = runner.load_source("team-v1")
    projection = runner.project(registry, bank, runner.load_profile(), origin=origin,
                                examples=runner.load_example_publications("team-v1"))
    corpus, queries, unjudged, dev_labels, targets = runner.build_workset(projection, bank, runner.load_intents())
    docs = {doc["content_id"]: doc for doc in corpus["documents"]}
    assert len(docs) == 280
    assert len(queries) == 200
    assert set(Counter(row["concept_id"] for row in queries).values()) == {5}
    assert Counter(q["expected_route"] for q in queries) == {"retrieve": 160, "empty": 40}
    example_slots = Counter(docs[target]["problem_id"].rsplit("-", 1)[1]
                            for qid, target in targets.items() if qid.endswith("-EXAMPLE"))
    assert example_slots == {"01": 14, "02": 13, "03": 13}
    grades = defaultdict(list)
    for pending, dev in zip(unjudged, dev_labels, strict=True):
        assert pending["relevance"] is None
        assert pending["content_sha256"] == dev["content_sha256"]
        assert dev["label_status"] == "synthetic_dev_target_from_intent_not_human_reviewed"
        if dev["relevance"] == 2:
            grades[dev["query_id"]].append(dev["content_id"])
    for query in queries:
        target = targets[query["query_id"]]
        if target is None:
            assert query["eligible_candidate_ids"] == []
        else:
            assert grades[query["query_id"]] == [target]
        if query["purpose"] == "example" and target is not None:
            doc = docs[target]
            assert doc["family_id"] not in query["excluded_family_ids"]
            assert not set(doc["lineage_ids"]) & set(query["excluded_lineage_ids"])
