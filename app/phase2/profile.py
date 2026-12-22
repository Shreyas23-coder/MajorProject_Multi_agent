"""Build deterministic student skill profiles from submitted assessments."""

from __future__ import annotations

import json
from datetime import UTC, datetime
from typing import Any

from app.db import connect_db
from app.phase2.grading import SKILLS, score_coding_skill, score_mcq_skill


def _topic_extremes(connection: Any, user_id: int) -> tuple[list[str], list[str]]:
    rows = connection.execute(
        """
        SELECT q.topic, COUNT(*) AS n,
               AVG(CASE WHEN a.is_correct = 1 THEN 1.0 ELSE 0.0 END) AS accuracy
        FROM attempts AS at
        JOIN attempt_questions AS aq ON aq.attempt_id = at.id
        JOIN questions AS q ON q.id = aq.question_id
        LEFT JOIN answers AS a
          ON a.attempt_id = aq.attempt_id AND a.question_id = aq.question_id
        WHERE at.user_id = ? AND at.status IN ('submitted', 'expired') AND q.topic IS NOT NULL
        GROUP BY q.topic
        HAVING COUNT(*) >= 3
        ORDER BY accuracy ASC, q.topic COLLATE NOCASE
        """,
        (user_id,),
    ).fetchall()
    weak = [str(row["topic"]) for row in rows[:3]]
    strong = [str(row["topic"]) for row in sorted(rows, key=lambda row: (-row["accuracy"], str(row["topic"]).casefold()))[:3]]
    return weak, strong


def build_profile(connection: Any, user_id: int) -> dict[str, Any]:
    """Aggregate all submitted MCQ answers and coding submissions for a student."""
    mcq_rows = connection.execute(
        """
        SELECT q.skill, q.difficulty,
               CASE WHEN a.is_correct = 1 THEN 1 ELSE 0 END AS is_correct
        FROM attempts AS at
        JOIN attempt_questions AS aq ON aq.attempt_id = at.id
        JOIN questions AS q ON q.id = aq.question_id
        LEFT JOIN answers AS a
          ON a.attempt_id = aq.attempt_id AND a.question_id = aq.question_id
        WHERE at.user_id = ? AND at.status IN ('submitted', 'expired')
        ORDER BY at.submitted_at, at.id, aq.position
        """,
        (user_id,),
    ).fetchall()
    coding_rows = connection.execute(
        """
        WITH latest_submissions AS (
            SELECT cs.attempt_id, cs.problem_id, cs.score, cs.id,
                   ROW_NUMBER() OVER (
                       PARTITION BY cs.attempt_id, cs.problem_id
                       ORDER BY cs.submitted_at DESC, cs.id DESC
                   ) AS row_number
            FROM code_submissions AS cs
            JOIN attempts AS at ON at.id = cs.attempt_id
            WHERE at.user_id = ? AND at.status IN ('submitted', 'expired')
        )
        SELECT cp.difficulty, ls.score
        FROM latest_submissions AS ls
        JOIN coding_problems AS cp ON cp.id = ls.problem_id
        WHERE ls.row_number = 1 AND ls.score IS NOT NULL
        ORDER BY ls.attempt_id, ls.id
        """,
        (user_id,),
    ).fetchall()

    grouped: dict[str, list[Any]] = {skill: [] for skill in SKILLS if skill != "Coding"}
    for row in mcq_rows:
        grouped.setdefault(str(row["skill"]), []).append(row)

    skill_data = {skill: score_mcq_skill(grouped.get(skill, [])) for skill in grouped}
    skill_data["Coding"] = score_coding_skill(coding_rows)
    for skill in SKILLS:
        skill_data.setdefault(
            skill,
            {"score": None, "n": 0, "confidence": "none", "level": "not enough data"},
        )

    # Seeded exhibition profiles have stored deterministic scores without a
    # real attempt history. Prefer computed results whenever an attempt exists.
    stored_scores = connection.execute(
        "SELECT skill, score, n, confidence, level FROM skill_scores WHERE user_id = ?",
        (user_id,),
    ).fetchall()
    for row in stored_scores:
        if row["skill"] in skill_data and skill_data[row["skill"]]["score"] is None and row["score"] is not None:
            skill_data[row["skill"]] = {
                "score": row["score"],
                "n": row["n"],
                "confidence": row["confidence"],
                "level": row["level"],
            }

    student = connection.execute(
        "SELECT semester, recruiter_visible FROM students WHERE user_id = ?", (user_id,)
    ).fetchone()
    weak_topics, strong_topics = _topic_extremes(connection, user_id)
    return {
        "user_id": user_id,
        "semester": student["semester"] if student else None,
        "recruiter_visible": bool(student["recruiter_visible"]) if student else False,
        "as_of": datetime.now(UTC).date().isoformat(),
        "skills": skill_data,
        "weak_topics": weak_topics,
        "strong_topics": strong_topics,
        "trend": {},
    }


def recompute_profile(user_id: int, *, attempt_id: int | None = None) -> dict[str, Any]:
    """Save current skill scores and a profile snapshot after an exam submit."""
    connection = connect_db()
    try:
        with connection:
            profile = build_profile(connection, user_id)
            now = datetime.now(UTC).isoformat()
            for skill, result in profile["skills"].items():
                connection.execute(
                    """
                    INSERT INTO skill_scores (user_id, skill, score, n, confidence, level, updated_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                    ON CONFLICT(user_id, skill) DO UPDATE SET
                        score=excluded.score, n=excluded.n, confidence=excluded.confidence,
                        level=excluded.level, updated_at=excluded.updated_at
                    """,
                    (
                        user_id,
                        skill,
                        result["score"],
                        result["n"],
                        result["confidence"],
                        result["level"],
                        now,
                    ),
                )
            connection.execute(
                """
                INSERT INTO profile_snapshots (user_id, attempt_id, profile_json, created_at)
                VALUES (?, ?, ?, ?)
                """,
                (user_id, attempt_id, json.dumps(profile, ensure_ascii=False), now),
            )
            return profile
    finally:
        connection.close()


def load_profile(user_id: int) -> dict[str, Any]:
    """Build the current profile from submitted work and student settings."""
    connection = connect_db()
    try:
        return build_profile(connection, user_id)
    finally:
        connection.close()
