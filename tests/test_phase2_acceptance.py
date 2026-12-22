"""Focused acceptance checks for import validation and exam timing."""

from __future__ import annotations

import csv
import json
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from scripts import import_coding, import_exams, import_questions


def test_question_importer_rejects_duplicate_ids_and_bad_answer_before_database_use(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    bank = tmp_path / "questions.csv"
    fields = import_questions.FIELDS
    row = {
        "id": "BAD-1",
        "skill": "DSA",
        "topic": "Arrays",
        "difficulty": "easy",
        "question": "A test question?",
        "option_a": "A",
        "option_b": "B",
        "option_c": "C",
        "option_d": "D",
        "correct": "Z",
        "explanation": "Test fixture only",
    }
    with bank.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        writer.writerow(row)
        writer.writerow(row)
    monkeypatch.setattr(import_questions, "CSV_PATH", bank)
    monkeypatch.setattr(import_questions, "EXHIBITION_CSV_PATH", tmp_path / "missing.csv")

    assert import_questions.main() == 1
    output = capsys.readouterr().err
    assert "duplicate id" in output
    assert "correct must be A, B, C, or D" in output


def test_coding_and_exam_import_validators_reject_invalid_definitions() -> None:
    with pytest.raises(ValueError, match="function_name must be a valid Python identifier"):
        import_coding.validate_problem(
            Path("invalid.yaml"),
            {
                "id": "BAD-CP",
                "title": "Bad function",
                "language": "python",
                "function_name": "not-valid",
                "difficulty": "easy",
                "topic": "Functions",
                "statement": "A test problem.",
                "starter_code": "def not_valid():\n    pass",
                "reference_solution": "def solve(): return None",
                "tests": [{"input": [], "expected": None}],
            },
        )
    with pytest.raises(ValueError, match="unknown MCQ skill"):
        import_exams.validate_sections([{"type": "mcq", "skill": "Unknown", "count": 1}])


def test_exam_autosave_survives_refresh_and_rejects_answers_after_server_deadline(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from app import db as database
    from app.phase2 import exam

    database_path = (tmp_path / "phase2-timer.sqlite3").resolve()
    monkeypatch.setattr(database, "DB_PATH", database_path)
    database.init_db()
    connection = database.connect_db()
    try:
        with connection:
            cursor = connection.execute(
                "INSERT INTO users (name, password_hash, role, created_at) VALUES (?, ?, 'student', ?)",
                ("Timer Student", "test-only", "2026-01-01T00:00:00+00:00"),
            )
            user_id = int(cursor.lastrowid)
            connection.execute("INSERT INTO students (user_id) VALUES (?)", (user_id,))
            connection.execute(
                """INSERT INTO questions
                   (id, skill, topic, difficulty, question, option_a, option_b,
                    option_c, option_d, correct, explanation)
                   VALUES ('TIMER-1', 'DSA', 'Arrays', 'easy', 'Question?', 'A', 'B', 'C', 'D', 'A', 'Why')"""
            )
            cursor = connection.execute(
                "INSERT INTO exams (title, semester, duration_min, sections_json) VALUES (?, 5, 1, ?)",
                ("Timer test", json.dumps([{"type": "mcq", "skill": "DSA", "count": 1}])),
            )
            exam_id = int(cursor.lastrowid)
    finally:
        connection.close()

    started_at = datetime(2026, 10, 18, 12, 0, tzinfo=UTC)
    monkeypatch.setattr(exam, "_utc_now", lambda: started_at)
    attempt = exam.start_attempt(user_id, exam_id)
    question_id = attempt["questions"][0]["id"]
    exam.save_answer(user_id, attempt["id"], question_id, "B")

    refreshed = exam.get_attempt(user_id, attempt["id"])
    assert refreshed["questions"][0]["chosen"] == "B"

    monkeypatch.setattr(exam, "_utc_now", lambda: started_at + timedelta(minutes=2))
    with pytest.raises(ValueError, match="deadline has passed"):
        exam.save_answer(user_id, attempt["id"], question_id, "A")
    assert exam.get_attempt(user_id, attempt["id"])["questions"][0]["chosen"] == "B"
