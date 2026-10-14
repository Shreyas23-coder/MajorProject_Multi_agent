"""Validate and import human-authored Python coding problems from YAML."""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from app.db import connect_db, init_db
from app.phase2.runner import run_problem

PROBLEM_DIR = PROJECT_ROOT / "Data" / "CodingProblems"
DIFFICULTIES = {"easy", "medium", "hard"}


def validate_problem(path: Path, raw: Any) -> dict[str, Any]:
    if not isinstance(raw, dict):
        raise ValueError("top-level YAML value must be a mapping")
    required = (
        "id",
        "title",
        "language",
        "function_name",
        "difficulty",
        "topic",
        "statement",
        "starter_code",
        "reference_solution",
        "tests",
    )
    missing = [field for field in required if raw.get(field) in (None, "")]
    if missing:
        raise ValueError(f"missing fields: {', '.join(missing)}")
    if str(raw["language"]).lower() != "python":
        raise ValueError("only Python problems are supported in this prototype")
    if str(raw["difficulty"]).lower() not in DIFFICULTIES:
        raise ValueError("difficulty must be easy, medium, or hard")
    function_name = str(raw["function_name"])
    if not function_name.isidentifier():
        raise ValueError("function_name must be a valid Python identifier")
    if not isinstance(raw["tests"], list) or not raw["tests"]:
        raise ValueError("tests must be a non-empty list")

    normalized_tests = []
    for number, case in enumerate(raw["tests"], start=1):
        if not isinstance(case, dict) or not isinstance(case.get("input"), list):
            raise ValueError(f"test {number} must have an input JSON argument list")
        if "expected" not in case:
            raise ValueError(f"test {number} has no expected result")
        if "hidden" in case and not isinstance(case["hidden"], bool):
            raise ValueError(f"test {number} hidden must be true or false")
        try:
            input_json = json.dumps(case["input"], ensure_ascii=False, allow_nan=False)
            expected_json = json.dumps(case["expected"], ensure_ascii=False, allow_nan=False)
        except (TypeError, ValueError) as exc:
            raise ValueError(f"test {number} contains a non-JSON value: {exc}") from None
        normalized_tests.append(
            {
                "input_json": input_json,
                "expected_json": expected_json,
                "hidden": bool(case.get("hidden", False)),
            }
        )

    return {
        "id": str(raw["id"]).strip(),
        "title": str(raw["title"]).strip(),
        "statement": str(raw["statement"]).strip(),
        "starter_code": str(raw["starter_code"]),
        "reference_solution": str(raw["reference_solution"]),
        "function_name": function_name,
        "difficulty": str(raw["difficulty"]).lower(),
        "topic": str(raw["topic"]).strip(),
        "tests": normalized_tests,
    }


def main() -> int:
    if not PROBLEM_DIR.is_dir():
        print(f"Coding problem folder not found: {PROBLEM_DIR}", file=sys.stderr)
        return 1
    try:
        import yaml
    except ImportError:
        print("Missing approved dependency PyYAML; use the project lock file.", file=sys.stderr)
        return 2

    problems: list[dict[str, Any]] = []
    errors: list[str] = []
    seen: set[str] = set()
    for path in sorted(PROBLEM_DIR.glob("*.yaml"), key=lambda item: item.name.casefold()):
        try:
            raw = yaml.safe_load(path.read_text(encoding="utf-8"))
            problem = validate_problem(path, raw)
            if problem["id"] in seen:
                raise ValueError(f"duplicate problem id {problem['id']!r}")
            seen.add(problem["id"])
            problems.append(problem)
        except (OSError, UnicodeError, ValueError, yaml.YAMLError) as exc:
            errors.append(f"{path.name}: {exc}")

    if errors:
        print("Coding problem import stopped:", file=sys.stderr)
        for error in errors:
            print(f"- {error}", file=sys.stderr)
        return 1
    if not problems:
        print(f"No YAML coding problems found in {PROBLEM_DIR}.", file=sys.stderr)
        return 1

    # The project spec requires every problem's reference solution to pass all
    # visible and hidden cases. These YAML files are trusted local inputs; the
    # prototype runner is not a security sandbox.
    for problem in problems:
        cases = [
            {
                "input": json.loads(case["input_json"]),
                "expected": json.loads(case["expected_json"]),
                "hidden": case["hidden"],
            }
            for case in problem["tests"]
        ]
        try:
            result = run_problem(
                code=problem["reference_solution"],
                function_name=problem["function_name"],
                test_cases=cases,
                include_hidden=True,
            )
        except ValueError as exc:
            print(
                f"Import stopped; reference solution for {problem['id']} was rejected: {exc}",
                file=sys.stderr,
            )
            return 1
        if result["passed"] != result["total"]:
            print(
                f"Import stopped; reference solution for {problem['id']} passed "
                f"{result['passed']}/{result['total']} cases.",
                file=sys.stderr,
            )
            return 1

    init_db()
    connection = connect_db()
    try:
        for problem in problems:
            existing = connection.execute(
                "SELECT title, statement, starter_code, function_name, difficulty, topic FROM coding_problems WHERE id = ?",
                (problem["id"],),
            ).fetchone()
            expected = tuple(problem[key] for key in ("title", "statement", "starter_code", "function_name", "difficulty", "topic"))
            if existing and tuple(existing) != expected:
                print(f"Import stopped; existing problem {problem['id']} has different content.", file=sys.stderr)
                return 1
            old_tests = connection.execute(
                "SELECT input_json, expected_json, hidden FROM test_cases WHERE problem_id = ? ORDER BY id",
                (problem["id"],),
            ).fetchall()
            new_tests = [
                (case["input_json"], case["expected_json"], int(case["hidden"]))
                for case in problem["tests"]
            ]
            if existing and [tuple(row) for row in old_tests] != new_tests:
                print(f"Import stopped; existing tests for {problem['id']} differ from this YAML.", file=sys.stderr)
                return 1

        with connection:
            for problem in problems:
                connection.execute(
                    """
                    INSERT OR IGNORE INTO coding_problems
                        (id, title, statement, starter_code, function_name, difficulty, topic)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                    """,
                    tuple(problem[key] for key in ("id", "title", "statement", "starter_code", "function_name", "difficulty", "topic")),
                )
                existing_tests = connection.execute(
                    "SELECT 1 FROM test_cases WHERE problem_id = ? LIMIT 1",
                    (problem["id"],),
                ).fetchone()
                if existing_tests is None:
                    connection.executemany(
                        """
                        INSERT INTO test_cases (problem_id, input_json, expected_json, hidden)
                        VALUES (?, ?, ?, ?)
                        """,
                        [
                            (problem["id"], case["input_json"], case["expected_json"], int(case["hidden"]))
                            for case in problem["tests"]
                        ],
                    )
    finally:
        connection.close()

    print(f"Imported or confirmed {len(problems)} coding problems.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
