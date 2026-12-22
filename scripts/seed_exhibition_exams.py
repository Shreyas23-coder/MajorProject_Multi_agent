"""Idempotently import the exhibition question bank and exam definitions."""

from __future__ import annotations

import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from scripts.import_exams import main as import_exams
from scripts.import_questions import main as import_questions


def main() -> int:
    question_result = import_questions()
    if question_result:
        return question_result
    return import_exams()


if __name__ == "__main__":
    raise SystemExit(main())
