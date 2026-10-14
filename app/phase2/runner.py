"""Prototype Python coding runner for trusted local demos.

This is not a security sandbox. The process timeout and banned-token scan are
only speed bumps; never expose this runner to untrusted users without OS-level
isolation and network/filesystem restrictions.
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import tempfile
import time
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

TIMEOUT_SECONDS = 2
OUTPUT_LIMIT = 10_000
RESULT_MARKER = "__CODEX_RESULT__"
BANNED_PATTERNS = (
    r"\bimport\s+os\b",
    r"\bfrom\s+os\b",
    r"\bimport\s+sys\b",
    r"\bfrom\s+sys\b",
    r"\bsubprocess\b",
    r"\bsocket\b",
    r"\bshutil\b",
    r"\bopen\s*\(",
    r"\b__import__\b",
    r"\beval\s*\(",
    r"\bexec\s*\(",
    r"\brequests\b",
    r"\burllib\b",
)


class CodeRejected(ValueError):
    """Raised when submitted code violates the prototype's safety checks."""


def validate_code(code: str) -> None:
    """Reject known risky imports and dynamic execution patterns."""
    for pattern in BANNED_PATTERNS:
        if re.search(pattern, code, flags=re.IGNORECASE):
            raise CodeRejected("Your code contains a restricted operation.")


def _run_case(
    code: str,
    function_name: str,
    arguments: Sequence[Any],
    expected: Any,
) -> tuple[bool, str]:
    if not function_name.isidentifier():
        raise ValueError("The problem has an invalid function name.")
    harness = (
        "import json, sys\n"
        f"from solution import {function_name}\n"
        "args = json.loads(sys.stdin.read())\n"
        f"print({RESULT_MARKER!r} + json.dumps({function_name}(*args), allow_nan=False))\n"
    )
    safe_env = {
        "PATH": os.environ.get("PATH", ""),
        "SYSTEMROOT": os.environ.get("SYSTEMROOT", ""),
        "WINDIR": os.environ.get("WINDIR", ""),
        "TEMP": os.environ.get("TEMP", tempfile.gettempdir()),
        "TMP": os.environ.get("TMP", tempfile.gettempdir()),
        "PYTHONIOENCODING": "utf-8",
        "PYTHONPATH": "",
    }

    with tempfile.TemporaryDirectory(prefix="vtu-code-") as temporary_directory:
        root = Path(temporary_directory)
        (root / "solution.py").write_text(code, encoding="utf-8")
        (root / "harness.py").write_text(harness, encoding="utf-8")
        stdout_path = root / "stdout.txt"
        stderr_path = root / "stderr.txt"
        with stdout_path.open("wb") as stdout_file, stderr_path.open("wb") as stderr_file:
            process = subprocess.Popen(
                [sys.executable, "harness.py"],
                stdin=subprocess.PIPE,
                stdout=stdout_file,
                stderr=stderr_file,
                cwd=root,
                env=safe_env,
            )
            try:
                assert process.stdin is not None
                process.stdin.write(
                    json.dumps(list(arguments), ensure_ascii=False, allow_nan=False).encode("utf-8")
                )
                process.stdin.close()
                deadline = time.monotonic() + TIMEOUT_SECONDS
                while process.poll() is None:
                    if stdout_path.stat().st_size > OUTPUT_LIMIT or stderr_path.stat().st_size > OUTPUT_LIMIT:
                        process.kill()
                        process.wait()
                        return False, "output limit exceeded"
                    if time.monotonic() >= deadline:
                        process.kill()
                        process.wait()
                        return False, "time limit exceeded"
                    time.sleep(0.02)
            except BrokenPipeError:
                process.wait()

        stdout_bytes = stdout_path.read_bytes()
        stderr_bytes = stderr_path.read_bytes()
        stdout = stdout_bytes[:OUTPUT_LIMIT].decode("utf-8", errors="replace")
        stderr = stderr_bytes[:OUTPUT_LIMIT].decode("utf-8", errors="replace")
        if len(stdout_bytes) > OUTPUT_LIMIT or len(stderr_bytes) > OUTPUT_LIMIT:
            return False, "output limit exceeded"
        if process.returncode != 0:
            return False, "runtime error"

        result_lines = [line for line in stdout.splitlines() if line.startswith(RESULT_MARKER)]
        if not result_lines:
            return False, "no JSON result was produced" if not stderr else "runtime error"
        try:
            actual = json.loads(result_lines[-1][len(RESULT_MARKER) :])
        except json.JSONDecodeError:
            return False, "invalid JSON result"
        return actual == expected, "passed" if actual == expected else "wrong answer"


def run_problem(
    *,
    code: str,
    function_name: str,
    test_cases: Sequence[Mapping[str, Any]],
    include_hidden: bool,
) -> dict[str, Any]:
    """Run visible tests or all tests; never return hidden inputs/expected values."""
    validate_code(code)
    selected = [
        (index, case)
        for index, case in enumerate(test_cases, start=1)
        if include_hidden or not bool(case.get("hidden", False))
    ]
    if not selected:
        raise ValueError("This problem has no test cases for the requested run.")

    passed = 0
    visible_results: list[dict[str, Any]] = []
    hidden_passed = 0
    hidden_total = 0
    for index, case in selected:
        input_value = case.get("input")
        if not isinstance(input_value, list):
            raise ValueError(f"Test case {index} has an invalid input format.")
        expected = case.get("expected")
        success, message = _run_case(code, function_name, input_value, expected)
        passed += int(success)
        hidden = bool(case.get("hidden", False))
        if hidden:
            hidden_total += 1
            hidden_passed += int(success)
        else:
            visible_results.append({"case": index, "passed": success, "message": message})

    return {
        "passed": passed,
        "total": len(selected),
        "visible_results": visible_results,
        "hidden_passed": hidden_passed if include_hidden else None,
        "hidden_total": hidden_total if include_hidden else None,
    }


def code_score(passed: int, total: int, ai_review: float | None = None) -> float:
    """Apply the documented 80% test score and optional 20% Qwen review score."""
    if total < 1 or not 0 <= passed <= total:
        raise ValueError("Test counts are invalid.")
    review = 0.0 if ai_review is None else float(ai_review)
    if not 0 <= review <= 100:
        raise ValueError("AI review must be between 0 and 100.")
    return round(80 * passed / total + 0.20 * review, 2)


def review_code(problem: Mapping[str, Any], code: str) -> tuple[dict[str, Any], float]:
    """Ask the local Qwen model for bounded style/approach feedback only."""
    from app.llm import chat

    result = chat(
        [
            {
                "role": "system",
                "content": (
                    "Review the student's Python solution for readability and approach. "
                    "Do not execute the code or infer test results. Return JSON with integer "
                    "readability and approach scores from 0 to 10, plus at most three short comments."
                ),
            },
            {
                "role": "user",
                "content": json.dumps(
                    {
                        "problem": problem.get("statement"),
                        "starter_code": problem.get("starter_code"),
                        "submission": code[:20_000],
                    },
                    ensure_ascii=False,
                ),
            },
        ],
        temperature=0,
        json_mode=True,
        think=False,
    )
    if not isinstance(result, dict):
        raise RuntimeError("The local model did not return a review object.")
    try:
        readability = int(result["readability"])
        approach = int(result["approach"])
    except (KeyError, TypeError, ValueError):
        raise RuntimeError("The local model review did not include valid scores.") from None
    if not 0 <= readability <= 10 or not 0 <= approach <= 10:
        raise RuntimeError("The local model review scores must be between 0 and 10.")
    comments = result.get("comments", [])
    if not isinstance(comments, list):
        comments = []
    normalized = {
        "readability": readability,
        "approach": approach,
        "comments": [str(comment)[:300] for comment in comments[:3]],
    }
    return normalized, float((readability + approach) * 5)
