import pytest

from app.phase2.grading import (
    confidence_for,
    level_for,
    score_coding_skill,
    score_mcq_skill,
)


@pytest.mark.parametrize(
    ("score", "expected"),
    [(None, "not enough data"), (39.99, "beginner"), (40, "intermediate"), (70, "strong")],
)
def test_level_boundaries(score: float | None, expected: str) -> None:
    assert level_for(score) == expected


def test_confidence_boundaries() -> None:
    assert [confidence_for(value) for value in (0, 5, 10, 20)] == [
        "none",
        "low",
        "medium",
        "high",
    ]


def test_mcq_score_is_difficulty_weighted_and_counts_unanswered_as_wrong() -> None:
    rows = [
        {"difficulty": "easy", "is_correct": True},
        {"difficulty": "medium", "is_correct": False},
        {"difficulty": "hard", "is_correct": True},
        {"difficulty": "easy", "is_correct": False},
        {"difficulty": "medium", "is_correct": True},
    ]
    result = score_mcq_skill(rows)
    assert result == {
        "score": 66.67,
        "n": 5,
        "confidence": "low",
        "level": "intermediate",
    }


def test_coding_profile_requires_two_problems_for_a_score() -> None:
    one_problem = score_coding_skill([{"difficulty": "easy", "score": 100}])
    two_problems = score_coding_skill(
        [
            {"difficulty": "easy", "score": 100},
            {"difficulty": "medium", "score": 50},
        ]
    )
    assert one_problem["score"] is None
    assert two_problems["score"] == 66.67
    assert two_problems["confidence"] == "low"
