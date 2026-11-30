"""Bộ dò lệch đề hiển thị / dữ liệu chấm / lời giải mẫu / mẫu lỗi (scripts/authoring/check_pilot_consistency.py)."""
import copy
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
sys.path.insert(0, str(ROOT / "scripts/authoring"))
from check_pilot_consistency import check_pack  # noqa: E402

CLEAN = {
    "families": [
        {"kind": "linear_substitution", "prompt": "Giải hệ {display}.",
         "problems": [["1*x+2*y=1; 3*x-1*y=10", "x; 1; (3,-1)", "x+2y=1; 3x−y=10"],
                      ["2*x-1*y=7; 1*x+3*y=14", "x; 1; (5,3)", "2x−y=7; x+3y=14"]],
         "example": ["1*x-2*y=-5; 4*x+1*y=7", "x; 1; (1,3)", "x−2y=−5; 4x+y=7"],
         "worked": "Từ x−2y=−5 suy ra x=2y−5. Thế vào 4x+y=7 được 9y=27 nên y=3, x=1.",
         "wrong": "x; 1; (3,1)", "hypothesis": "Có thể sai dấu khi chuyển vế.",
         "question": "Khi chuyển −y sang vế kia, dấu thay đổi thế nào?"},
        {"kind": "numeric", "prompt": "Rút gọn phân số {display}.",
         "problems": [["54/72", "3/4", "54/72"], ["88/104", "11/13", "88/104"]],
         "example": ["72/120", "3/5", "72/120"],
         "worked": "ƯCLN của 72 và 120 là 24, chia cả tử và mẫu cho 24 được 3/5.",
         "wrong": "9/12", "hypothesis": "Có thể dừng trước khi phân số đạt dạng tối giản.",
         "question": "Tử và mẫu còn ước chung nào không?"},
        {"kind": "numeric", "prompt": "Tính {display}.",
         "problems": [["13-(-8)", "21", "13−(−8)"], ["-7-(-15)", "8", "−7−(−15)"]],
         "example": ["9-(-6)", "15", "9−(−6)"],
         "worked": "Trừ một số âm là cộng số đối: 9 + 6 = 15.",
         "wrong": "5", "hypothesis": "Có thể giữ nguyên dấu trừ trước số âm.",
         "question": "Số đối của −8 là gì?"},
    ],
}


def checks(spec):
    findings, _ = check_pack("Test", "T01", spec)
    return {(item["check"], item["where"]) for item in findings}


def test_clean_pack_has_no_warnings():
    assert checks(CLEAN) == set()


def test_display_that_differs_from_checker_data_is_flagged():
    spec = copy.deepcopy(CLEAN)
    spec["families"][0]["problems"][0][2] = "x+2y=1; 3x−y=13"
    assert ("display", "F1-P1") in checks(spec)


def test_worked_example_about_another_problem_is_flagged():
    spec = copy.deepcopy(CLEAN)
    spec["families"][0]["worked"] = "Từ 2x−y=7 suy ra y=2x−7. Thế vào 5x+2y=22 được 9x=36 nên x=4."
    assert ("worked", "F1-EX") in checks(spec)


def test_not_fully_reduced_error_must_keep_the_value():
    spec = copy.deepcopy(CLEAN)
    spec["families"][1]["wrong"] = "8/12"
    assert ("wrong", "F2-P1") in checks(spec)


def test_diagnostic_question_quoting_another_problem_is_flagged():
    spec = copy.deepcopy(CLEAN)
    spec["families"][2]["question"] = "Số đối của −15 là gì?"
    assert ("error_text", "F3-P1") in checks(spec)


def test_square_root_prompt_that_repeats_the_root_is_flagged():
    spec = {"families": [{"kind": "square_root", "prompt": "Tính căn bậc hai số học của {display}.",
                          "problems": [["324", "18", "√324"], ["529", "23", "√529"]],
                          "example": ["676", "26", "√676"], "worked": "26² = 676 nên √676 = 26.",
                          "wrong": "-18", "hypothesis": "Nhầm với hai nghiệm.", "question": "Có thể âm không?"}]}
    assert ("prompt", "F1-P1") in checks(spec)


def test_value_with_flipped_sign_is_flagged():
    spec = copy.deepcopy(CLEAN)
    spec["families"][2]["problems"][0][2] = "−21"  # dữ liệu chấm 13−(−8) = 21
    assert ("display", "F3-P1") in checks(spec)


def test_equation_written_with_sides_swapped_still_matches():
    spec = copy.deepcopy(CLEAN)
    spec["families"][0]["problems"][0][2] = "1=x+2y; 10=3x−y"
    assert ("display", "F1-P1") not in checks(spec)


def test_substituted_value_must_match_checker_data():
    spec = {"families": [{"kind": "evaluate", "prompt": "Tính {display}.",
                          "problems": [["2*x-5 @ -4", "-13", "f(x)=2x−5 tại x=−4"],
                                       ["3*x+1 @ 2", "7", "f(x)=3x+1 tại x=2"]],
                          "example": ["x*x-1 @ 3", "8", "f(x)=x²−1 tại x=3"],
                          "worked": "Thay x=3: 3² − 1 = 8.", "wrong": "-3",
                          "hypothesis": "Có thể quên dấu âm.", "question": "Em thay x bằng số nào?"}]}
    assert checks(spec) == set()
    spec["families"][0]["problems"][0][2] = "f(x)=2x−5 tại x=99"
    assert ("display", "F1-P1") in checks(spec)
