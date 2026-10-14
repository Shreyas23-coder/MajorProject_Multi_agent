"""Deterministic scoring functions for assessments and skill profiles."""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from typing import Any

SKILLS = (
    "DSA",
    "DBMS",
    "OS",
    "Networks",
    "Aptitude",
    "JavaScript",
    "React",
    "Backend",
    "Cloud",
    "AI",
    "Coding",
)
DIFFICULTY_WEIGHT = {"easy": 1, "medium": 2, "hard": 3}


def level_for(score: float | None) -> str:
    """Map a score to the documented skill level."""
    if score is None:
        return "not enough data"
    if score >= 70:
        return "strong"
    if score >= 40:
        return "intermediate"
    return "beginner"


def confidence_for(question_count: int) -> str:
    """Return MCQ confidence from the number of answered exam questions."""
    if question_count < 5:
        return "none"
    if question_count < 10:
        return "low"
    if question_count < 20:
        return "medium"
    return "high"


def score_mcq_skill(rows: Iterable[Mapping[str, Any]]) -> dict[str, Any]:
    """Compute a difficulty-weighted score; unanswered rows count as wrong."""
    numerator = 0
    denominator = 0
    count = 0
    for row in rows:
        difficulty = str(row["difficulty"]).lower()
        if difficulty not in DIFFICULTY_WEIGHT:
            raise ValueError(f"Unknown question difficulty: {difficulty}")
        weight = DIFFICULTY_WEIGHT[difficulty]
        denominator += weight
        count += 1
        if bool(row["is_correct"]):
            numerator += weight

    confidence = confidence_for(count)
    score = round(100 * numerator / denominator, 2) if confidence != "none" else None
    return {
        "score": score,
        "n": count,
        "confidence": confidence,
        "level": level_for(score),
    }


def score_coding_skill(rows: Iterable[Mapping[str, Any]]) -> dict[str, Any]:
    """Aggregate coding problem scores by problem difficulty."""
    numerator = 0.0
    denominator = 0
    count = 0
    for row in rows:
        difficulty = str(row["difficulty"]).lower()
        if difficulty not in DIFFICULTY_WEIGHT:
            raise ValueError(f"Unknown problem difficulty: {difficulty}")
        score = float(row["score"])
        if not 0 <= score <= 100:
            raise ValueError("Coding problem score must be between 0 and 100.")
        weight = DIFFICULTY_WEIGHT[difficulty]
        numerator += score * weight
        denominator += weight
        count += 1

    if count < 2:
        confidence = "none"
        score = None
    else:
        confidence = "low" if count < 4 else "medium"
        score = round(numerator / denominator, 2)
    return {
        "score": score,
        "n": count,
        "confidence": confidence,
        "level": level_for(score),
    }
