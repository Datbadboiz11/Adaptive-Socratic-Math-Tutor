"""Nhập nhãn test của người gán độc lập, đo đồng thuận và hòa giải (research/scenarios/rater_labels.py)."""
import json
from pathlib import Path
import sys

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
sys.path.insert(0, str(ROOT))
from research.scenarios import rater_labels as tl  # noqa: E402

VERSION = "adaptive-approved-test-9.9.9"
IDS = {"AT-01", "AT-02", "AT-03"}
SKILLS = {"SK-A01-EVALUATE", "SK-A02-DISTRIBUTE"}


def case(sid: str, acceptable="", forbidden="", detail="", rationale="") -> str:
    return "\n".join([f"## {sid}. Concept A01", "", "- Bài đang làm: Tính 1+1.", "- Lịch sử:",
                      "  - Học sinh nộp (Tính 1+1.): 3  [chấm: sai]",
                      f"- Action chấp nhận được: {acceptable}", f"- Action bị cấm: {forbidden}",
                      f"- Intent hoặc skill cần hướng tới (nếu cần): {detail}", f"- Lý do: {rationale}", ""])


def sheet(*cases: str, version: str = VERSION) -> str:
    return "\n".join([f"# Phiếu gán nhãn độc lập: {version}", "", "Mỗi ca ...", "", *cases])


def write(tmp_path, name, text) -> Path:
    path = tmp_path / name
    path.write_text(text, encoding="utf-8")
    return path


def import_both(tmp_path, first: str, second: str):
    out = tmp_path / "labels"
    tl.import_rater("cuong", write(tmp_path, "c.md", first), VERSION, IDS, SKILLS, out)
    tl.import_rater("hoang", write(tmp_path, "h.md", second), VERSION, IDS, SKILLS, out)
    return tl.load_raters(VERSION, out)


def test_a_filled_sheet_becomes_one_raters_labels(tmp_path):
    first_case = case("AT-01", "Diagnose, minimal_hint", "không có", "elicit_reasoning sk-a01-evaluate",
                      "Sai một lần,").replace("một lần,", "một lần,\n  chưa rõ vì sao.")
    text = sheet(first_case, case("AT-02"), case("AT-03", "**next_problem**", "backtrack", "", "Đúng."))
    path, missing = tl.import_rater("cuong", write(tmp_path, "c.md", text), VERSION, IDS, SKILLS, tmp_path)
    record = tl.load_raters(VERSION, tmp_path)["cuong"]
    first = record.labels["AT-01"]
    assert path.name == "approved_test.cuong.json" and missing == ["AT-02"]
    assert [a.value for a in first.acceptable_actions] == ["diagnose", "minimal_hint"]
    assert first.forbidden_actions == [] and first.acceptable_target_skill_ids == ["SK-A01-EVALUATE"]
    assert [i.value for i in first.acceptable_intents] == ["elicit_reasoning"]
    assert first.rationale == "Sai một lần, chưa rõ vì sao."
    assert [a.value for a in record.labels["AT-03"].forbidden_actions] == ["backtrack"]


def test_rq2_case_ids_are_read_from_a_markdown_sheet():
    text = sheet(case("RQ2-01", "backtrack", "next_problem", "review_prerequisite", "Nền sai ba lần."))
    labels, missing = tl.read_labels(text, VERSION, {"RQ2-01", "RQ2-02"}, SKILLS)
    assert list(labels) == ["RQ2-01"] and missing == ["RQ2-02"]

@pytest.mark.parametrize("filled, message", [
    (case("AT-01", "diagnos", "", "", "x"), "action không có trong danh sách: diagnos"),
    (case("AT-01", "diagnose", "", "", ""), "chưa có lý do"),
    (case("AT-01", "", "next_problem", "", "x"), "chưa có action chấp nhận được"),
    (case("AT-01", "diagnose", "", "SK-Z99", "x"), "không phải intent hay skill: SK-Z99"),
    (case("AT-01", "diagnose", "diagnose", "", "x"), "overlap"),
    (case("AT-01", "diagnose", "", "minimal_hint_only", "x"), "không phải intent hay skill"),
    (case("AT-09", "diagnose", "", "", "x"), "ca không có trong bộ test: AT-09"),
])
def test_a_wrong_entry_is_reported_with_its_case(tmp_path, filled, message):
    with pytest.raises(ValueError, match=message):
        tl.import_rater("cuong", write(tmp_path, "c.md", sheet(filled)), VERSION, IDS, SKILLS, tmp_path)


def test_an_intent_of_an_action_that_is_not_acceptable_is_refused(tmp_path):
    with pytest.raises(ValueError, match="AT-01: .*not acceptable"):
        tl.import_rater("cuong", write(tmp_path, "c.md", sheet(case("AT-01", "diagnose", "", "independent_check", "x"))),
                        VERSION, IDS, SKILLS, tmp_path)


def test_a_sheet_for_another_version_is_refused(tmp_path):
    old = sheet(case("AT-01", "diagnose", "", "", "x"), version="adaptive-approved-test-0.1.0")
    with pytest.raises(ValueError, match="cần phiếu mới"):
        tl.import_rater("cuong", write(tmp_path, "c.md", old), VERSION, IDS, SKILLS, tmp_path)


def test_kappa_is_cohens_kappa():
    # po 0.7, pe 0.5 → kappa 0.4
    pairs = [(True, True)] * 20 + [(True, False)] * 5 + [(False, True)] * 10 + [(False, False)] * 15
    assert tl.kappa(pairs) == pytest.approx(0.4)
    assert tl.kappa([(True, True)] * 3) is None


def test_agreement_counts_and_lists_only_cases_that_differ(tmp_path):
    raters = import_both(
        tmp_path,
        sheet(case("AT-01", "diagnose", "next_problem", "", "a"), case("AT-02", "minimal_hint", "", "", "b"),
              case("AT-03", "clarify", "", "", "c")),
        sheet(case("AT-01", "diagnose", "next_problem", "", "khác lý do"), case("AT-02", "diagnose", "minimal_hint", "", "d")))
    result = tl.agreement(raters)
    pair = result["pairs"][0]
    assert result["shared"] == ["AT-01", "AT-02"] and result["incomplete"] == ["AT-03"]
    assert result["disputed"] == ["AT-02"]
    assert pair["same_acceptable"] == 1 and pair["identical"] == 1 and pair["conflicts"] == ["AT-02"]
    assert "Ca cần hòa giải: 1" in tl.report(result)


def test_adjudication_sheet_round_trip_gives_adjudicated_labels(tmp_path):
    raters = import_both(
        tmp_path,
        sheet(case("AT-01", "diagnose", "next_problem", "", "a"), case("AT-02", "minimal_hint", "", "", "b")),
        sheet(case("AT-01", "diagnose", "next_problem", "", "a2"), case("AT-02", "diagnose", "minimal_hint", "", "d")))
    disputed = tl.agreement(raters)["disputed"]
    blank = tl.adjudication_sheet(raters, disputed, sheet(case("AT-01"), case("AT-02")), VERSION)
    assert "## AT-01" not in blank and "- Nhãn của hoang: chấp nhận diagnose; cấm minimal_hint" in blank
    assert "minimal_hint (cuong chấp nhận, hoang cấm)" in blank
    assert blank.count("- Action chấp nhận được:") == 1

    final, pending = tl.adjudicate(raters, VERSION, blank, SKILLS)
    assert list(final.labels) == ["AT-01"] and pending == ["AT-02"]
    assert final.labels["AT-01"].rationale == "cuong: a | hoang: a2"

    filled = blank.replace("- Action chấp nhận được: ", "- Action chấp nhận được: diagnose, minimal_hint") \
                  .replace("- Lý do: ", "- Lý do: Chưa biết vì sao sai nên hỏi trước; gợi ý nhỏ vẫn chấp nhận được.") \
                  .replace("- Ghi chú hòa giải: ", "- Ghi chú hòa giải: hoang đồng ý bỏ cấm minimal_hint")
    final, pending = tl.adjudicate(raters, VERSION, filled, SKILLS, by="member3")
    label = final.labels["AT-02"]
    assert pending == [] and label.review_status == "adjudicated" and label.author == "member3"
    assert [l.rater for l in label.independent_labels] == ["cuong", "hoang"]
    assert label.adjudication_note == "hoang đồng ý bỏ cấm minimal_hint"

    path = write(tmp_path, "final.json", final.model_dump_json())
    assert tl.load_final(VERSION, path)["AT-02"] == label
    with pytest.raises(ValueError, match="hòa giải lại"):
        tl.load_final("adaptive-approved-test-0.0.1", path)
    assert tl.load_final(VERSION, tmp_path / "missing.json") == {}


def review_json(entries: dict[str, tuple], kind="independent_review", version=VERSION) -> str:
    return json.dumps({"schema_version": "adaptive-scenario-review-1.0", "kind": kind, "dataset_version": version,
                       "reviewer": "R1", "entries": [
                           {"scenario_id": sid, "acceptable_actions": ok, "forbidden_actions": no,
                            "acceptable_intents": intents, "acceptable_target_skill_ids": [], "rationale": "r",
                            **({"correction": note} if note else {})}
                           for sid, (ok, no, intents, note) in entries.items()]})


def test_a_review_json_imports_like_a_sheet_and_ai_drafts_are_refused(tmp_path):
    text = review_json({"AT-01": (["diagnose"], ["backtrack"], ["elicit_reasoning"], None)})
    path, missing = tl.import_rater("cuong", write(tmp_path, "r.json", text), VERSION, IDS, SKILLS, tmp_path)
    label = tl.load_raters(VERSION, tmp_path)["cuong"].labels["AT-01"]
    assert missing == ["AT-02", "AT-03"] and [i.value for i in label.acceptable_intents] == ["elicit_reasoning"]
    with pytest.raises(ValueError, match="AI gán"):
        tl.import_rater("hoang", write(tmp_path, "a.json", review_json({}, kind="ai_draft")), VERSION, IDS, SKILLS,
                        tmp_path)


def test_one_raters_labels_are_approved_with_corrections_and_the_original_kept(tmp_path):
    original = review_json({"AT-01": (["diagnose", "scaffold"], [], [], None), "AT-02": (["minimal_hint"], [], [], None)})
    tl.import_rater("cuong", write(tmp_path, "r.json", original), VERSION, IDS, SKILLS, tmp_path)
    rater = tl.load_raters(VERSION, tmp_path)["cuong"]
    fixed = review_json({"AT-01": (["diagnose"], [], [], "bỏ scaffold ở mức 0"), "AT-02": (["minimal_hint"], [], [], None)})
    final = tl.approve(rater, VERSION, fixed, SKILLS, by="member3").labels
    assert all(l.test_ready and l.review_status == "human_approved" for l in final.values())
    assert [a.value for a in final["AT-01"].acceptable_actions] == ["diagnose"]
    assert final["AT-01"].adjudication_note == "bỏ scaffold ở mức 0" and final["AT-02"].adjudication_note is None
    assert [a.value for a in final["AT-01"].independent_labels[0].acceptable_actions] == ["diagnose", "scaffold"]
    silent = review_json({"AT-01": (["diagnose"], [], [], None)})
    with pytest.raises(ValueError, match="không có ghi chú sửa"):
        tl.approve(rater, VERSION, silent, SKILLS, by="member3")
    with pytest.raises(ValueError, match="khác người gán"):
        tl.approve(rater, VERSION, None, SKILLS, by="cuong")


def test_agreement_needs_two_raters(tmp_path):
    tl.import_rater("cuong", write(tmp_path, "c.md", sheet(case("AT-01", "diagnose", "", "", "a"))),
                    VERSION, IDS, SKILLS, tmp_path)
    with pytest.raises(ValueError, match="ít nhất hai người"):
        tl.agreement(tl.load_raters(VERSION, tmp_path))


def test_the_real_blank_sheet_parses_as_all_cases_unlabeled():
    path = ROOT / "data" / "scenarios" / "test-blind-full.md"
    if not path.exists():
        pytest.skip("phiếu gán nhãn nằm trong data/, không có trong git")
    version, cases = tl.parse_sheet(path.read_text(encoding="utf-8"))
    assert version.startswith("adaptive-approved-test-") and len(cases) == 134
    assert all(tl.to_label(raw, SKILLS) is None for raw in cases.values())
