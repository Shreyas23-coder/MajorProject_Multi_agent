import pytest

from app.phase2.runner import CodeRejected, code_score, run_problem, validate_code


def test_runner_passes_visible_and_hidden_cases_without_returning_hidden_values() -> None:
    result = run_problem(
        code="def add(a, b):\n    return a + b\n",
        function_name="add",
        test_cases=[
            {"input": [2, 3], "expected": 5, "hidden": False},
            {"input": [8, 1], "expected": 9, "hidden": True},
        ],
        include_hidden=True,
    )
    assert result["passed"] == 2
    assert result["total"] == 2
    assert result["hidden_passed"] == result["hidden_total"] == 1
    assert result["visible_results"] == [
        {"case": 1, "passed": True, "message": "passed"}
    ]


def test_runner_marks_wrong_answer() -> None:
    result = run_problem(
        code="def add(a, b):\n    return a - b\n",
        function_name="add",
        test_cases=[{"input": [2, 3], "expected": 5, "hidden": False}],
        include_hidden=False,
    )
    assert result["passed"] == 0


def test_runner_stops_infinite_loop() -> None:
    result = run_problem(
        code="def loop():\n    while True:\n        pass\n",
        function_name="loop",
        test_cases=[{"input": [], "expected": None, "hidden": False}],
        include_hidden=False,
    )
    assert result["visible_results"][0]["message"] == "time limit exceeded"


def test_runner_rejects_banned_imports() -> None:
    with pytest.raises(CodeRejected):
        validate_code("import os\n")


def test_coding_score_uses_test_and_review_weights() -> None:
    assert code_score(1, 2, 75) == 55
