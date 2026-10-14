from app.phase2.matcher import recognize_role, score_job


ROLES = [
    {
        "role": "Backend Developer",
        "title_keywords": ["backend developer", "backend engineer"],
        "weights": {"Backend": 0.6, "DBMS": 0.4},
    }
]


def test_role_recognition_ignores_senior_positions() -> None:
    assert recognize_role("Junior Backend Developer", ROLES) == ROLES[0]
    assert recognize_role("Senior Backend Developer", ROLES) is None


def test_job_fit_returns_matched_and_missing_skills() -> None:
    result = score_job(
        {"title": "Junior Backend Developer", "snippet": "Python and SQL"},
        {"Backend": {"score": 80}, "DBMS": {"score": 30}},
        target=60,
        roles=ROLES,
        synonyms={"Backend": ["python"], "DBMS": ["sql"]},
    )
    assert result is not None
    assert result["fit"] == 79
    assert result["matched_skills"] == ["Backend"]
    assert result["missing_skills"] == ["DBMS"]
    assert result["skill_hits"] == ["Backend", "DBMS"]
