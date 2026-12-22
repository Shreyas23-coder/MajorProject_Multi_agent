"""Server-side exam lifecycle and safe question serialization."""

from __future__ import annotations

import json
import random
from datetime import UTC, datetime, timedelta
from typing import Any

from app.db import connect_db
from app.phase2.grading import SKILLS
from app.phase2.profile import recompute_profile

CHOICES = {"A", "B", "C", "D"}


def _utc_now() -> datetime:
    return datetime.now(UTC)


def _parse_time(value: str) -> datetime:
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    return parsed.replace(tzinfo=UTC) if parsed.tzinfo is None else parsed


def _pick_questions(
    connection: Any,
    skill: str,
    count: int,
    already_used: set[str],
    topics: list[str] | None = None,
) -> list[str]:
    if skill not in SKILLS:
        raise ValueError(f"Unknown exam skill: {skill}")
    if topics:
        placeholders = ", ".join("?" for _ in topics)
        candidates = connection.execute(
            f"SELECT id, difficulty FROM questions WHERE skill = ? AND active = 1 AND topic IN ({placeholders})",
            (skill, *topics),
        ).fetchall()
    else:
        candidates = connection.execute(
            "SELECT id, difficulty FROM questions WHERE skill = ? AND active = 1",
            (skill,),
        ).fetchall()
    available = [row for row in candidates if row["id"] not in already_used]
    if len(available) < count:
        raise ValueError(
            f"Question bank has {len(available)} unused {skill} questions, but this exam needs {count}."
        )

    randomizer = random.SystemRandom()
    buckets = {
        difficulty: [row for row in available if row["difficulty"] == difficulty]
        for difficulty in ("easy", "medium", "hard")
    }
    for bucket in buckets.values():
        randomizer.shuffle(bucket)

    base, remainder = divmod(count, 3)
    quotas = {difficulty: base for difficulty in buckets}
    for difficulty in ("easy", "medium", "hard")[:remainder]:
        quotas[difficulty] += 1

    selected: list[str] = []
    selected_set: set[str] = set()
    for difficulty in buckets:
        take = min(quotas[difficulty], len(buckets[difficulty]))
        selected.extend(row["id"] for row in buckets[difficulty][:take])
        selected_set.update(row["id"] for row in buckets[difficulty][:take])

    remaining = [row for row in available if row["id"] not in selected_set]
    randomizer.shuffle(remaining)
    selected.extend(row["id"] for row in remaining[: count - len(selected)])
    already_used.update(selected)
    return selected


def start_attempt(user_id: int, exam_id: int) -> dict[str, Any]:
    """Select and freeze an exam paper, returning only public question data."""
    connection = connect_db()
    try:
        exam = connection.execute(
            "SELECT * FROM exams WHERE id = ? AND active = 1", (exam_id,)
        ).fetchone()
        if not exam:
            raise ValueError("Exam was not found or is inactive.")
        sections = json.loads(exam["sections_json"])
        if not isinstance(sections, list) or not sections:
            raise ValueError("Exam has no valid sections.")

        used_question_ids: set[str] = set()
        question_ids: list[str] = []
        problem_ids: list[str] = []
        for section in sections:
            if not isinstance(section, dict):
                raise ValueError("Each exam section must be a mapping.")
            section_type = section.get("type")
            if section_type == "mcq":
                count = int(section.get("count", 0))
                if count < 1:
                    raise ValueError("MCQ section count must be positive.")
                question_ids.extend(
                    _pick_questions(
                        connection,
                        str(section.get("skill", "")),
                        count,
                        used_question_ids,
                        [str(topic) for topic in section.get("topics", [])] or None,
                    )
                )
            elif section_type == "coding":
                ids = section.get("problems")
                if not isinstance(ids, list) or not ids:
                    raise ValueError("Coding section must list problem IDs.")
                for problem_id in ids:
                    if problem_id in problem_ids:
                        raise ValueError(f"Coding problem {problem_id!r} is repeated.")
                    exists = connection.execute(
                        "SELECT 1 FROM coding_problems WHERE id = ?", (problem_id,)
                    ).fetchone()
                    if not exists:
                        raise ValueError(f"Coding problem {problem_id!r} was not imported.")
                    problem_ids.append(str(problem_id))
            else:
                raise ValueError(f"Unsupported exam section type: {section_type!r}")

        started = _utc_now()
        deadline = started + timedelta(minutes=int(exam["duration_min"]))
        with connection:
            cursor = connection.execute(
                """
                INSERT INTO attempts (user_id, exam_id, started_at, deadline_at, status)
                VALUES (?, ?, ?, ?, 'in_progress')
                """,
                (user_id, exam_id, started.isoformat(), deadline.isoformat()),
            )
            attempt_id = int(cursor.lastrowid)
            connection.executemany(
                "INSERT INTO attempt_questions (attempt_id, question_id, position) VALUES (?, ?, ?)",
                [(attempt_id, question_id, position) for position, question_id in enumerate(question_ids)],
            )
            connection.executemany(
                "INSERT INTO attempt_problems (attempt_id, problem_id, position) VALUES (?, ?, ?)",
                [(attempt_id, problem_id, position) for position, problem_id in enumerate(problem_ids)],
            )
        return get_attempt(user_id, attempt_id)
    finally:
        connection.close()


def get_attempt(user_id: int, attempt_id: int) -> dict[str, Any]:
    """Return the frozen paper without correct answers or hidden test cases."""
    connection = connect_db()
    try:
        attempt = connection.execute(
            """
            SELECT at.id, at.exam_id, at.started_at, at.deadline_at, at.status,
                   e.title, e.sections_json
            FROM attempts AS at JOIN exams AS e ON e.id = at.exam_id
            WHERE at.id = ? AND at.user_id = ?
            """,
            (attempt_id, user_id),
        ).fetchone()
        if not attempt:
            raise ValueError("Attempt was not found.")

        section_names: dict[int, str] = {}
        coding_section_name = "Coding"
        next_position = 0
        for section in json.loads(attempt["sections_json"]):
            if section.get("type") == "mcq":
                section_name = str(section.get("name") or section.get("skill") or "Section")
                for position in range(next_position, next_position + int(section.get("count", 0))):
                    section_names[position] = section_name
                next_position += int(section.get("count", 0))
            elif section.get("type") == "coding":
                coding_section_name = str(section.get("name") or "Coding")

        question_rows = connection.execute(
            """
            SELECT q.id, q.skill, q.topic, q.difficulty, q.question,
                   q.option_a, q.option_b, q.option_c, q.option_d, aq.position,
                   a.chosen
            FROM attempt_questions AS aq
            JOIN questions AS q ON q.id = aq.question_id
            LEFT JOIN answers AS a ON a.attempt_id = aq.attempt_id AND a.question_id = aq.question_id
            WHERE aq.attempt_id = ? ORDER BY aq.position
            """,
            (attempt_id,),
        ).fetchall()
        questions = [
            {
                "id": row["id"],
                "skill": row["skill"],
                "topic": row["topic"],
                "difficulty": row["difficulty"],
                "question": row["question"],
                "options": {
                    "A": row["option_a"],
                    "B": row["option_b"],
                    "C": row["option_c"],
                    "D": row["option_d"],
                },
                "chosen": row["chosen"],
                "position": row["position"],
                "section_name": section_names.get(row["position"], row["skill"]),
            }
            for row in question_rows
        ]

        problem_rows = connection.execute(
            """
            SELECT cp.id, cp.title, cp.statement, cp.starter_code, cp.function_name,
                   cp.difficulty, cp.topic, ap.position
            FROM attempt_problems AS ap
            JOIN coding_problems AS cp ON cp.id = ap.problem_id
            WHERE ap.attempt_id = ? ORDER BY ap.position
            """,
            (attempt_id,),
        ).fetchall()
        problems = []
        for row in problem_rows:
            visible_tests = connection.execute(
                """
                SELECT input_json, expected_json FROM test_cases
                WHERE problem_id = ? AND hidden = 0 ORDER BY id
                """,
                (row["id"],),
            ).fetchall()
            problems.append(
                {
                    "id": row["id"],
                    "title": row["title"],
                    "statement": row["statement"],
                    "starter_code": row["starter_code"],
                    "function_name": row["function_name"],
                    "difficulty": row["difficulty"],
                    "topic": row["topic"],
                    "examples": [
                        {"input": json.loads(test["input_json"]), "expected": json.loads(test["expected_json"])}
                        for test in visible_tests
                    ],
                    "position": row["position"],
                    "section_name": coding_section_name,
                }
            )

        return {
            "id": attempt["id"],
            "exam_id": attempt["exam_id"],
            "title": attempt["title"],
            "started_at": attempt["started_at"],
            "deadline_at": attempt["deadline_at"],
            "status": attempt["status"],
            "questions": questions,
            "coding_problems": problems,
            "coding_section_name": coding_section_name,
        }
    finally:
        connection.close()


def save_answer(user_id: int, attempt_id: int, question_id: str, chosen: str) -> None:
    """Autosave an MCQ answer after checking ownership, status, and server deadline."""
    normalized = chosen.upper()
    if normalized not in CHOICES:
        raise ValueError("Answer must be A, B, C, or D.")
    connection = connect_db()
    try:
        attempt = connection.execute(
            "SELECT status, deadline_at FROM attempts WHERE id = ? AND user_id = ?",
            (attempt_id, user_id),
        ).fetchone()
        if not attempt:
            raise ValueError("Attempt was not found.")
        if attempt["status"] != "in_progress":
            raise ValueError("This attempt is no longer accepting answers.")
        if _utc_now() > _parse_time(attempt["deadline_at"]):
            raise ValueError("The exam deadline has passed; answers are closed.")
        exists = connection.execute(
            "SELECT 1 FROM attempt_questions WHERE attempt_id = ? AND question_id = ?",
            (attempt_id, question_id),
        ).fetchone()
        if not exists:
            raise ValueError("Question is not part of this attempt.")

        with connection:
            connection.execute(
                """
                INSERT INTO answers (attempt_id, question_id, chosen, answered_at)
                VALUES (?, ?, ?, ?)
                ON CONFLICT(attempt_id, question_id) DO UPDATE SET
                    chosen=excluded.chosen, answered_at=excluded.answered_at,
                    is_correct=NULL
                """,
                (attempt_id, question_id, normalized, _utc_now().isoformat()),
            )
    finally:
        connection.close()


def submit_attempt(user_id: int, attempt_id: int) -> dict[str, Any]:
    """Grade server-side, freeze the attempt, then update the skill profile."""
    connection = connect_db()
    try:
        attempt = connection.execute(
            "SELECT status, deadline_at FROM attempts WHERE id = ? AND user_id = ?",
            (attempt_id, user_id),
        ).fetchone()
        if not attempt:
            raise ValueError("Attempt was not found.")
        if attempt["status"] != "in_progress":
            raise ValueError("This attempt has already been submitted or expired.")
        expired = _utc_now() > _parse_time(attempt["deadline_at"])
        status = "expired" if expired else "submitted"
        submitted_at = _utc_now().isoformat()
        with connection:
            connection.execute(
                """
                UPDATE answers SET is_correct = CASE
                    WHEN chosen = (SELECT correct FROM questions WHERE id = answers.question_id)
                    THEN 1 ELSE 0 END
                WHERE attempt_id = ?
                """,
                (attempt_id,),
            )
            connection.execute(
                "UPDATE attempts SET status = ?, submitted_at = ? WHERE id = ?",
                (status, submitted_at, attempt_id),
            )
            summary = connection.execute(
                """
                SELECT COUNT(*) AS total,
                       SUM(CASE WHEN a.is_correct = 1 THEN 1 ELSE 0 END) AS correct
                FROM attempt_questions AS aq
                LEFT JOIN answers AS a
                  ON a.attempt_id = aq.attempt_id AND a.question_id = aq.question_id
                WHERE aq.attempt_id = ?
                """,
                (attempt_id,),
            ).fetchone()
        profile = recompute_profile(user_id, attempt_id=attempt_id)
        return {
            "attempt_id": attempt_id,
            "status": status,
            "total_questions": int(summary["total"] or 0),
            "correct_answers": int(summary["correct"] or 0),
            "profile": profile,
        }
    finally:
        connection.close()
