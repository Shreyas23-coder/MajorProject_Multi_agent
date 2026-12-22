import json

import app.db as database
from app.phase2 import exam as exam_service
from app.phase2 import jobs
from app.phase2.jd import analyze_job_description
import pytest


@pytest.fixture
def initialized_demo_db():
    """Initialize the autouse fixture's isolated temporary database."""
    database.init_db()
    return database


def test_jobs_without_adzuna_credentials_are_labeled_sample_data(initialized_demo_db, monkeypatch):
    monkeypatch.setattr(jobs, "ADZUNA_APP_ID", "")
    monkeypatch.setattr(jobs, "ADZUNA_APP_KEY", "")
    monkeypatch.setenv("JSEARCH_API_KEY", "")
    monkeypatch.setattr(jobs, "load_profile", lambda _user_id: {"skills": {}})
    monkeypatch.setattr(
        jobs,
        "_reserve_api_call",
        lambda: (_ for _ in ()).throw(AssertionError("sample fallback must not reserve an API call")),
    )

    result = jobs.find_jobs(7)

    assert result["sample_data"] is True
    assert "not live" in result["banner"].lower()
    assert result["jobs"]
    assert all(item["sample_data"] and item["source"] == "sample" for item in result["jobs"])
    assert all(item["fit"] is None for item in result["jobs"])


def test_jobs_without_jsearch_credentials_are_labeled_sample_data(initialized_demo_db, monkeypatch):
    monkeypatch.setenv("JSEARCH_API_KEY", "")
    monkeypatch.setattr(jobs, "load_profile", lambda _user_id: {"skills": {}})
    monkeypatch.setattr(
        jobs,
        "_reserve_api_call",
        lambda: (_ for _ in ()).throw(AssertionError("sample fallback must not reserve an API call")),
    )

    result = jobs.find_jobs(7)

    assert result["sample_data"] is True
    assert "not live" in result["banner"].lower()
    assert result["jobs"]
    assert all(item["sample_data"] and item["source"] == "sample" for item in result["jobs"])


def test_jobs_low_profile_response_has_sample_data_false(monkeypatch):
    monkeypatch.setenv("JSEARCH_API_KEY", "test-only-key")
    monkeypatch.setattr(jobs, "load_profile", lambda _user_id: {"skills": {}})
    monkeypatch.setattr(jobs, "get_job_preferences", lambda _user_id: None)

    result = jobs.find_jobs(7)

    assert {"jobs", "banner", "cache_hits", "attribution", "sample_data"} <= result.keys()
    assert result["sample_data"] is False
    assert result["jobs"] == []


def test_job_description_gives_a_roadmap_when_no_profile_scores_exist():
    result = analyze_job_description(
        "Build REST APIs and backend services. Work with SQL databases and write Python code.",
        {},
        title="Junior Backend Developer",
    )

    assert result["fit"] is None
    assert result["skills_used"] == 0
    assert "Backend" in result["gaps"]
    assert "DBMS" in result["gaps"]
    assert result["roadmap"]


def test_demo_exam_grades_server_side_and_keeps_keys_out_of_attempt(monkeypatch, tmp_path):
    monkeypatch.setattr(database, "DB_PATH", tmp_path / "phase2-test.db")
    database.init_db()
    connection = database.connect_db()
    try:
        with connection:
            cursor = connection.execute(
                "INSERT INTO users (name, password_hash, role, created_at) VALUES (?, ?, ?, ?)",
                ("Demo Student", "test-only", "student", "2026-01-01T00:00:00+00:00"),
            )
            user_id = int(cursor.lastrowid)
            connection.execute("INSERT INTO students (user_id, semester, branch) VALUES (?, 5, 'CSE')", (user_id,))
            for index, difficulty in enumerate(("easy", "easy", "medium", "medium", "hard"), start=1):
                connection.execute(
                    """INSERT INTO questions
                       (id, skill, topic, difficulty, question, option_a, option_b,
                        option_c, option_d, correct, explanation)
                       VALUES (?, 'DSA', 'Stacks', ?, ?, 'Correct', 'Wrong B', 'Wrong C', 'Wrong D', 'A', 'Test key')""",
                    (f"TEST-{index}", difficulty, f"Question {index}"),
                )
            connection.execute(
                """INSERT INTO coding_problems
                   (id, title, statement, starter_code, function_name, difficulty, topic)
                   VALUES ('CP001', 'Two Sum', 'Return the two indices.', 'def two_sum(nums, target):\\n    pass', 'two_sum', 'easy', 'Arrays')"""
            )
            connection.execute(
                "INSERT INTO test_cases (problem_id, input_json, expected_json, hidden) VALUES ('CP001', ?, ?, 0)",
                (json.dumps([[2, 7], 9]), json.dumps([0, 1])),
            )
            connection.execute(
                "INSERT INTO test_cases (problem_id, input_json, expected_json, hidden) VALUES ('CP001', ?, ?, 1)",
                (json.dumps([[4, 4], 8]), json.dumps([0, 1])),
            )
            cursor = connection.execute(
                "INSERT INTO exams (title, semester, duration_min, sections_json) VALUES (?, 5, 30, ?)",
                ("Test exam", json.dumps([{"type": "mcq", "skill": "DSA", "count": 5}, {"type": "coding", "problems": ["CP001"]}])),
            )
            exam_id = int(cursor.lastrowid)
    finally:
        connection.close()

    attempt = exam_service.start_attempt(user_id, exam_id)
    assert len(attempt["questions"]) == 5
    assert all("correct" not in item and "explanation" not in item for item in attempt["questions"])
    assert len(attempt["coding_problems"][0]["examples"]) == 1
    assert "hidden" not in json.dumps(attempt["coding_problems"])

    for item in attempt["questions"]:
        exam_service.save_answer(user_id, attempt["id"], item["id"], "A")
    result = exam_service.submit_attempt(user_id, attempt["id"])
    assert result["correct_answers"] == result["total_questions"] == 5
    assert result["profile"]["skills"]["DSA"]["score"] == 100
