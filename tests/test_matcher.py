import pytest

from app.phase2 import matcher
from app.phase2.matcher import recognize_role, score_job
from app.phase2.roles import load_role_templates, load_skill_synonyms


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
    assert result["fit"] == 74
    assert result["matched_skills"] == ["Backend"]
    assert result["missing_skills"] == ["DBMS"]
    assert result["skill_hits"] == ["Backend", "DBMS"]


def test_documented_backend_intern_matcher_example() -> None:
    scores = {
        "DSA": 72,
        "DBMS": 55,
        "Backend": 40,
        "JavaScript": 50,
        "Coding": 80,
        "Networks": 30,
        "OS": 45,
        "Aptitude": 65,
    }
    _, roles = load_role_templates()
    result = score_job(
        {"title": "Node.js Backend Intern", "snippet": "node.js, mongodb, REST API"},
        scores,
        roles=roles,
        synonyms={
            "JavaScript": ["node.js"],
            "DBMS": ["mongodb"],
            "Backend": ["rest api", "backend"],
        },
    )
    assert result is not None
    assert result["role_guess"] == "Backend Developer"
    assert abs(result["fit"] - 68) <= 1
    assert result["missing_skills"] == ["Backend"]
    assert result["matched_skills"] == ["DSA"]


def test_problem_solving_and_sql_synonyms_adjust_all_matching_skills() -> None:
    _, roles = load_role_templates()
    backend_role = next(role for role in roles if role["role"] == "Backend Developer")
    result = score_job(
        {"title": "Junior Backend Developer", "snippet": "strong problem-solving and SQL"},
        {"DSA": 60, "Aptitude": 60, "DBMS": 60, "Backend": 60},
        target=60,
        roles=[backend_role],
        synonyms=load_skill_synonyms(),
    )
    assert result is not None
    assert {"DSA", "Aptitude", "DBMS"} <= set(result["skill_hits"])


def test_frontend_job_fit_uses_eighty_point_job_target() -> None:
    frontend = {
        "role": "Frontend Developer",
        "title_keywords": ["frontend"],
        "weights": {"JavaScript": 0.55, "React": 0.45},
    }
    result = score_job(
        {"title": "Frontend Developer", "description": "JavaScript and React"},
        {"JavaScript": 70, "React": 60},
        target=60,
        roles=[frontend],
        synonyms={},
    )

    assert result is not None
    assert result["fit"] < 100


def test_backend_and_frontend_strengths_change_fit_for_same_frontend_job() -> None:
    frontend = {
        "role": "Frontend Developer",
        "title_keywords": ["frontend"],
        "weights": {"JavaScript": 0.55, "React": 0.45},
    }
    job = {"title": "Frontend Developer", "description": "JavaScript and React"}
    backend_strong = {"JavaScript": 35, "React": 30, "Backend": 95}
    frontend_strong = {"JavaScript": 90, "React": 85, "Backend": 35}

    backend_fit = score_job(job, backend_strong, target=60, roles=[frontend], synonyms={})
    frontend_fit = score_job(job, frontend_strong, target=60, roles=[frontend], synonyms={})

    assert backend_fit is not None and frontend_fit is not None
    assert backend_fit["fit"] != frontend_fit["fit"]


def test_rank_jobs_breaks_ties_by_matched_skills_then_recency(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(matcher, "load_role_templates", lambda: (60, []))
    monkeypatch.setattr(matcher, "load_skill_synonyms", lambda: {})

    def scored(job, *_args, **_kwargs):
        return {
            **job,
            "fit": job["fit"],
            "matched_skills": job["matched_skills"],
            "group": "Top matches",
        }

    monkeypatch.setattr(matcher, "score_job", scored)
    jobs = [
        {"title": "fewer skills", "fit": 80, "matched_skills": ["JavaScript"], "posted_at": "2026-10-17"},
        {"title": "newer", "fit": 80, "matched_skills": ["JavaScript", "React"], "posted_at": "2026-10-18"},
        {"title": "more skills, older", "fit": 80, "matched_skills": ["JavaScript", "React"], "posted_at": "2026-10-16"},
        {"title": "higher fit", "fit": 81, "matched_skills": [], "posted_at": "2026-10-15"},
    ]

    assert [job["title"] for job in matcher.rank_jobs(jobs, {})] == [
        "higher fit",
        "newer",
        "more skills, older",
        "fewer skills",
    ]
