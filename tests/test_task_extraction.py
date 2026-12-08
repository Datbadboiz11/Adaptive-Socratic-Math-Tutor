"""LLM extraction dùng chung cho mọi dạng bài và chỗ nối vào lượt nộp bài trên web. Không gọi mạng."""
import json
from pathlib import Path
import sys

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
from app import extraction_runtime, tutor  # noqa: E402
from app.extraction.task_extractor import PROMPT_VERSION, TaskExtractor, has_math  # noqa: E402
from app.llm.client import LLMCall, LLMTimeout  # noqa: E402
from app.llm.fakes import FakeLLMClient  # noqa: E402
from app.math_validator import validate  # noqa: E402
from app.member2_runtime import runtime_catalog  # noqa: E402


def problem(problem_id):
    return next(item.private for key, item in runtime_catalog().items() if key[0] == problem_id)


LINEAR = "D-E02-M1-ORIG02-P-03"      # 4(x−3)=20
EXPAND = "D-A04-M2-ORIG02-P-01"      # 4*x*(3*x-7)
PRODUCT = "D-N02-M2-ORIG02-P-01"     # (-13)*(-4)

MIXED_RIGHT = ["em nhân 4 vào ngoặc được 4x - 12 = 20", "chuyển 12 sang phải thì 4x = 32", "chia 4 được x = 8"]
MIXED_WRONG = ["em nhân 4 vào ngoặc được 4x - 3 = 20", "chuyển vế 4x = 23", "x = 23/4"]


def spans(*items):
    return {"status": "extracted", "spans": list(items), "reasons": []}


@pytest.fixture
def llm(monkeypatch):
    """Bật LLM bằng client giả; trả client để test nạp đầu ra."""
    fake = FakeLLMClient(model="gpt-4o-mini")
    monkeypatch.setenv("LLM_ENABLED", "true")
    monkeypatch.setenv("LLM_PROVIDER", "openai")
    monkeypatch.setenv("OPENAI_API_KEY", "test-key")
    monkeypatch.delenv("TUTOR_EXTRACTION", raising=False)
    monkeypatch.setattr(extraction_runtime, "client_factory", lambda settings: fake)
    return fake


def submit(problem_id, steps, **state):
    prepared = {"problem": problem(problem_id), "steps": steps, "action": "submit", **state}
    return extraction_runtime.revalidate(prepared, validate(prepared["problem"], steps), validate=validate)


# ---------------------------------------------------------------- bộ chấm báo dòng không đọc được

def test_validator_reports_the_lines_it_skipped():
    item = problem(LINEAR)
    assert validate(item, ["4x - 12 = 20", "4x = 32", "x = 8"])["unread_lines"] == []
    assert validate(item, MIXED_RIGHT)["unread_lines"] == [1, 2, 3]
    wrong = validate(item, MIXED_WRONG)
    assert wrong["unread_lines"] == [1, 2]
    # Không có extraction, lỗi phân phối ở dòng 1 bị bỏ qua: bộ chấm chỉ thấy đáp án sai ở dòng 3.
    assert wrong["assessment"]["first_error_step"] == 3


def test_only_lines_with_math_are_worth_extracting():
    assert has_math("em nhân 4 vào ngoặc được 4x - 12 = 20")
    assert has_math("kết quả là 52")
    assert not has_math("nhân phân phối rồi chuyển vế")


# ---------------------------------------------------------------- chấm lại sau khi tách

def test_mixed_correct_work_is_graded_instead_of_asking_to_rewrite(llm):
    llm.push(spans("4x - 12 = 20", "4x = 32", "x = 8"))
    result = submit(LINEAR, MIXED_RIGHT)
    assert result["assessment"]["assessment_status"] == "verified_correct"
    assert result["extraction"]["status"] == "extracted" and result["extraction"]["lines"] == [1, 2, 3]
    assert result["extraction"]["prompt_version"] == PROMPT_VERSION


def test_mixed_wrong_work_finds_the_real_first_error(llm):
    llm.push(spans("4x - 3 = 20", "4x = 23", "x = 23/4"))
    a = submit(LINEAR, MIXED_WRONG)["assessment"]
    assert a["assessment_status"] == "verified_incorrect"
    assert a["first_error_step"] == 1 and a["misconception_candidate"] == "M_EQ_DIST_01"


def test_error_step_points_to_the_line_the_student_wrote(llm):
    llm.push(spans("4x - 3 = 20", "4x = 23", "x = 23/4"))
    steps = ["Bài làm của em:", "nhân 4 vào ngoặc được 4x - 3 = 20", "4x = 23", "vậy x = 23/4"]
    a = submit(LINEAR, steps)["assessment"]
    assert a["first_error_step"] == 2
    assert all(not e.startswith("step:1:") for e in a["evidence"])


@pytest.mark.parametrize("problem_id, steps, extracted", [
    (EXPAND, ["nhân 4x vào từng hạng tử được 12x^2 - 28x"], "12x^2 - 28x"),
    (PRODUCT, ["âm nhân âm ra dương nên kết quả là 52"], "52"),
])
def test_other_task_kinds_use_the_same_extractor(llm, problem_id, steps, extracted):
    llm.push(spans(extracted))
    assert submit(problem_id, steps)["assessment"]["assessment_status"] == "verified_correct"


# ---------------------------------------------------------------- chốt chặn và đường lui

@pytest.mark.parametrize("output, reason", [
    (spans("4x - 12 = 20", "4x = 23", "x = 23/4"), "not_verbatim"),   # LLM sửa bước sai thành đúng
    (spans("4x = 23", "x = 23/4"), "unextracted_math"),               # bỏ sót bước sai
    (spans("3 = 20", "4x = 23", "x = 23/4"), "partial_span"),          # cắt mất một phần biểu thức
    ({"status": "needs_clarification", "spans": [], "reasons": ["math_in_words"]}, "math_in_words"),
    (LLMTimeout(8000.0), "llm_unavailable"),
    ('{"status": "extracted"', "llm_invalid_output"),
])
def test_unfaithful_or_failed_extraction_keeps_the_old_grading(llm, output, reason):
    llm.push(output)
    before = validate(problem(LINEAR), MIXED_WRONG)
    result = submit(LINEAR, MIXED_WRONG)
    assert result["assessment"]["first_error_step"] == before["assessment"]["first_error_step"] == 3
    assert result["extraction"]["status"] == "needs_clarification" and result["extraction"]["reasons"] == [reason]


def test_a_span_the_validator_cannot_read_is_rejected(llm):
    llm.push(spans("x = 8"))
    item = problem(LINEAR)
    validation = validate(item, ["vậy x = 8"])
    result = extraction_runtime.revalidate(
        {"problem": item, "steps": ["vậy x = 8"], "action": "submit"}, validation,
        validate=lambda p, s: {**validate(p, s), "unread_lines": [1]})
    assert result["assessment"] == validation["assessment"]
    assert result["extraction"]["reasons"] == ["validator_unreadable"]


def test_a_number_mentioned_in_words_is_not_taken_as_a_step(llm):
    llm.push(spans("4x", "12x^2 - 28x"))
    result = submit(EXPAND, ["nhân 4x vào từng hạng tử được 12x^2 - 28x"])
    assert result["extraction"]["reasons"] == ["partial_span"]


def test_clean_work_never_calls_the_model(llm):
    result = submit(LINEAR, ["4x - 12 = 20", "4x = 32", "x = 8"])
    assert result["assessment"]["assessment_status"] == "verified_correct"
    assert "extraction" not in result and llm.requests == []


def test_prose_only_lines_do_not_call_the_model(llm):
    result = submit(LINEAR, ["nhân phân phối rồi chuyển vế", "4x - 12 = 20", "4x = 32", "x = 8"])
    assert result["assessment"]["assessment_status"] == "verified_correct" and llm.requests == []


@pytest.mark.parametrize("setup", ["off", "no_key", "call_limit"])
def test_extraction_is_skipped_without_a_model(llm, monkeypatch, setup):
    state = {}
    if setup == "off":
        monkeypatch.setenv("TUTOR_EXTRACTION", "off")
    elif setup == "no_key":
        monkeypatch.setenv("OPENAI_API_KEY", "")
    else:
        state["llm_allowed"] = False
    result = submit(LINEAR, MIXED_RIGHT, **state)
    assert result["assessment"]["assessment_status"] == "needs_clarification"
    assert "extraction" not in result and llm.requests == []


def test_only_the_problem_prompt_and_the_work_are_sent(llm):
    llm.push(spans("4x - 12 = 20", "4x = 32", "x = 8"))
    submit(LINEAR, MIXED_RIGHT)
    sent = json.loads(llm.requests[0]["input"])
    assert sent == {"problem": "Giải phương trình 4(x−3)=20.", "lines": MIXED_RIGHT}


def test_answer_formats_with_semicolons_stay_in_one_span():
    fake = FakeLLMClient([spans("S=9; P=14")])
    out = TaskExtractor(fake)("Viète", ["em tính được S=9; P=14"])
    assert out.status == "extracted" and out.steps == ["S=9; P=14"]


def test_refusal_is_logged_as_an_error():
    fake = FakeLLMClient([LLMCall(text=None, model_id="gpt-4o-mini", input_tokens=1, cached_input_tokens=0,
                                  output_tokens=1, latency_ms=1.0, refusal="no")])
    out = TaskExtractor(fake)("đề", ["được x = 8"])
    assert out.reasons == ["llm_invalid_output"] and out.usage.error == "refusal"


def test_web_validate_node_runs_extraction(llm, monkeypatch):
    llm.push(spans("4x - 3 = 20", "4x = 23", "x = 23/4"))
    monkeypatch.setattr(tutor, "validate_bounded", validate)
    monkeypatch.setattr(extraction_runtime, "validate_bounded", validate)
    out = tutor.validate_turn({"problem": problem(LINEAR), "steps": MIXED_WRONG, "action": "submit"})
    assert out["validation"]["assessment"]["first_error_step"] == 1


def test_a_middle_span_the_validator_skips_is_allowed(llm):
    # Bộ chấm bỏ qua dòng giữa không đọc được, như với bài gõ thường; chỉ dòng cuối phải đọc được.
    llm.push(spans("x khác 19", "R∖{19}"))
    result = submit("D-F02-M2-ORIG02-P-01", ["mẫu khác 0 nên x khác 19, tập xác định là R∖{19}"])
    assert result["assessment"]["assessment_status"] == "verified_correct"


def test_a_wrong_middle_step_with_a_right_final_answer_is_not_trusted(llm):
    llm.push(spans("18/6 = 3", "(3,-20)"))
    steps = ["hoành độ đỉnh là 18/6 = 3 nên đỉnh (3,-20)"]
    result = submit("D-F05-M2-ORIG02-P-01", steps)
    assert result["assessment"]["assessment_status"] == "needs_clarification"
    assert result["extraction"]["reasons"] == ["final_answer_correct"]
