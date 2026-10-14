"""Measure Phase 1 top-five retrieval against a human-reviewed CSV."""

from __future__ import annotations

import csv
import sys
import time
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from app.phase1.retrieval import retrieve_notes

EVALUATION_PATH = PROJECT_ROOT / "Data" / "QuestionBank" / "retrieval_eval.csv"


def _same_file(actual: str, expected: str) -> bool:
    normalize = lambda value: value.replace("\\", "/").casefold().strip("/")
    actual_normalized = normalize(actual)
    expected_normalized = normalize(expected)
    return actual_normalized == expected_normalized or actual_normalized.endswith(
        "/" + expected_normalized
    )


def main() -> int:
    if not EVALUATION_PATH.is_file():
        print(
            f"Evaluation file not found: {EVALUATION_PATH}\n"
            "Copy retrieval_eval.csv.example to retrieval_eval.csv and replace the sample "
            "with 20 real questions and reviewed expected files/modules.",
            file=sys.stderr,
        )
        return 1

    with EVALUATION_PATH.open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        required = {"query", "subject", "module", "expected_file"}
        if not required.issubset(reader.fieldnames or []):
            print("Evaluation CSV needs query, subject, module, and expected_file columns.", file=sys.stderr)
            return 1
        cases = [
            {key: (row.get(key) or "").strip() for key in required}
            for row in reader
            if any((row.get(key) or "").strip() for key in required)
        ]

    if len(cases) != 20:
        print(f"The retrieval gate requires exactly 20 reviewed rows; found {len(cases)}.", file=sys.stderr)
        return 1
    if any(not all(case.values()) for case in cases):
        print("Every evaluation row must fill query, subject, module, and expected_file.", file=sys.stderr)
        return 1

    hits = 0
    total_seconds = 0.0
    for number, case in enumerate(cases, start=1):
        try:
            module = int(case["module"])
        except ValueError:
            print(f"Row {number}: module must be an integer.", file=sys.stderr)
            return 1
        started = time.perf_counter()
        results = retrieve_notes(case["query"], subject=case["subject"], module=module, k=5)
        elapsed = time.perf_counter() - started
        total_seconds += elapsed
        hit = any(_same_file(str(result["metadata"].get("file", "")), case["expected_file"]) for result in results)
        hits += int(hit)
        print(f"{number:02d}/20 {'HIT' if hit else 'MISS'} {elapsed:.3f}s {case['expected_file']}")

    passed = hits >= 16
    print(
        f"\nRetrieval gate: {hits}/20 hit in top 5; "
        f"average query time {total_seconds / 20:.3f}s; "
        f"{'PASS' if passed else 'NOT PASSING'} (required: 16/20)."
    )
    return 0 if passed else 2


if __name__ == "__main__":
    raise SystemExit(main())
