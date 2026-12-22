"""Temporary-database end-to-end flow for exam, profile, and job matching."""

from __future__ import annotations

import json
import secrets
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient


SKILLS = ("JavaScript", "React", "DSA", "DBMS", "Aptitude")


def _insert_test_fixture_questions(database: Any) -> int:
    """Create test-only exam questions; never writes the QuestionBank files."""
    connection = database.connect_db()
    try:
        with connection:
            for skill in SKILLS:
                connection.executemany(
                    """
                    INSERT INTO questions (
                        id, skill, topic, difficulty, question,
                        option_a, option_b, option_c, option_d, correct, explanation
                    ) VALUES (?, ?, ?, 'easy', ?, 'Choice A', 'Choice B', 'Choice C', 'Choice D', 'A', ?)
                    """,
                    [
                        (
                            f"E2E_TEST_FIXTURE_{skill.upper()}_{index}",
                            skill,
                            f"Test fixture {skill}",
                            f"[TEST FIXTURE ONLY] {skill} question {index}?",
                            f"Test fixture explanation for {skill} question {index}.",
                        )
                        for index in range(1, 6)
                    ],
                )
            connection.execute(
                """INSERT INTO coding_problems
                   (id, title, statement, starter_code, function_name, difficulty, topic)
                   VALUES (?, ?, ?, ?, ?, ?, ?)""",
                (
                    "E2E_TEST_FIXTURE_CODE",
                    "Test fixture coding problem",
                    "Return the supplied value.",
                    "def identity(value):\n    return value",
                    "identity",
                    "easy",
                    "Test fixture coding",
                ),
            )
            connection.executemany(
                "INSERT INTO test_cases (problem_id, input_json, expected_json, hidden) VALUES (?, ?, ?, ?)",
                [
                    ("E2E_TEST_FIXTURE_CODE", "[1]", "1", 0),
                    ("E2E_TEST_FIXTURE_CODE", "[2]", "246813579", 1),
                ],
            )
            sections = [
                {"type": "mcq", "skill": skill, "count": 5, "name": skill}
                for skill in SKILLS
            ]
            sections.append({"type": "coding", "problems": ["E2E_TEST_FIXTURE_CODE"], "name": "Coding"})
            cursor = connection.execute(
                "INSERT INTO exams (title, semester, duration_min, sections_json) VALUES (?, ?, ?, ?)",
                (
                    "E2E test fixture exam",
                    5,
                    60,
                    json.dumps(sections),
                ),
            )
            return int(cursor.lastrowid)
    finally:
        connection.close()


def _register_and_login(client: TestClient, name: str, usn: str, email: str) -> int:
    password = f"E2E-{secrets.token_urlsafe(14)}-A1!"
    registration = client.post(
        "/auth/register",
        json={"name": name, "usn": usn, "email": email, "password": password},
    )
    assert registration.status_code == 201, registration.text
    user_id = int(registration.json()["id"])
    login = client.post("/auth/login", json={"identifier": email, "password": password})
    assert login.status_code == 200, login.text
    assert client.get("/auth/me").json()["id"] == user_id
    return user_id


def _answer_attempt(client: TestClient, attempt: dict[str, Any], correct_counts: dict[str, int]) -> None:
    counts_seen = {skill: 0 for skill in SKILLS}
    for question in attempt["questions"]:
        skill = question["skill"]
        chosen = "A" if counts_seen[skill] < correct_counts[skill] else "B"
        counts_seen[skill] += 1
        response = client.post(
            f"/phase2/attempts/{attempt['id']}/answers",
            json={"question_id": question["id"], "chosen": chosen},
        )
        assert response.status_code == 200, response.text
        assert response.json() == {"status": "saved"}
    assert counts_seen == {skill: 5 for skill in SKILLS}


def test_exam_profile_job_flow_is_persistent_and_user_isolated(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("JOB_DEMO_MODE", "0")
    monkeypatch.setenv("JSEARCH_API_KEY", "test-fixture-only-key")

    from app import db as database
    from app.main import app
    from app.phase2 import jobs

    database_path = Path(database.DB_PATH).resolve()
    project_database = (Path(__file__).resolve().parents[1] / "app.db").resolve()
    assert database_path != project_database
    assert database_path.parent == tmp_path.resolve()
    database.init_db()
    exam_id = _insert_test_fixture_questions(database)

    sample_path = Path(__file__).resolve().parents[1] / "Docs" / "jsearch_sample_response.json"
    provider_payload = json.loads(sample_path.read_text(encoding="utf-8"))
    provider_rows = provider_payload["data"]["jobs"]
    sample_job = next(
        mapped
        for raw in provider_rows
        if (mapped := jobs._normalize_job(raw)) is not None and mapped["url"]
    )
    provider_job = {
        **sample_job,
        "title": "Junior Frontend Developer",
        "description": "JavaScript React DSA DBMS Aptitude frontend role.",
        "snippet": "JavaScript React DSA DBMS Aptitude frontend role.",
        "posted_at": datetime.now(UTC).isoformat(),
        "sample_data": False,
        "provider": "jsearch",
        "source": "jsearch",
    }
    monkeypatch.setattr(jobs, "_search", lambda _query, _country="in", **_kwargs: [dict(provider_job)])
    monkeypatch.setattr(
        jobs.httpx,
        "get",
        lambda *_args, **_kwargs: pytest.fail("The mocked end-to-end test attempted an HTTP call."),
    )

    with TestClient(app) as first, TestClient(app) as second:
        first_id = _register_and_login(first, "Flow Student One", "FLOW001", "flow-one@example.invalid")
        second_id = _register_and_login(second, "Flow Student Two", "FLOW002", "flow-two@example.invalid")
        assert first_id != second_id

        first_start = first.post(f"/phase2/exams/{exam_id}/attempts")
        second_start = second.post(f"/phase2/exams/{exam_id}/attempts")
        assert first_start.status_code == second_start.status_code == 201
        first_attempt = first_start.json()
        second_attempt = second_start.json()
        for attempt in (first_attempt, second_attempt):
            assert len(attempt["questions"]) == 25
            assert all("correct" not in item and "explanation" not in item for item in attempt["questions"])
            assert len(attempt["coding_problems"]) == 1
            assert len(attempt["coding_problems"][0]["examples"]) == 1
            assert "246813579" not in json.dumps(attempt)
            assert "hidden" not in json.dumps(attempt).casefold()

        first_counts = {"JavaScript": 2, "React": 4, "DSA": 0, "DBMS": 0, "Aptitude": 0}
        second_counts = {"JavaScript": 3, "React": 2, "DSA": 5, "DBMS": 5, "Aptitude": 5}
        _answer_attempt(first, first_attempt, first_counts)
        _answer_attempt(second, second_attempt, second_counts)

        first_submit = first.post(f"/phase2/attempts/{first_attempt['id']}/submit")
        second_submit = second.post(f"/phase2/attempts/{second_attempt['id']}/submit")
        assert first_submit.status_code == second_submit.status_code == 200
        assert first_submit.json()["status"] == second_submit.json()["status"] == "submitted"

        first_profile_response = first.get("/profile/me")
        second_profile_response = second.get("/profile/me")
        assert first_profile_response.status_code == second_profile_response.status_code == 200
        first_profile = first_profile_response.json()
        second_profile = second_profile_response.json()
        assert first_profile["user_id"] == first_id
        assert second_profile["user_id"] == second_id
        for skill, correct in first_counts.items():
            expected = correct * 20
            assert first_profile["skills"][skill]["score"] == expected
            assert first_profile["skills"][skill]["n"] == 5
            assert first_profile["skills"][skill]["level"] == (
                "strong" if expected >= 70 else "intermediate" if expected >= 40 else "beginner"
            )
        for skill, correct in second_counts.items():
            expected = correct * 20
            assert second_profile["skills"][skill]["score"] == expected
            assert second_profile["skills"][skill]["n"] == 5
            assert second_profile["skills"][skill]["level"] == (
                "strong" if expected >= 70 else "intermediate" if expected >= 40 else "beginner"
            )

        connection = database.connect_db()
        try:
            saved_snapshot_users = {
                row["user_id"]
                for row in connection.execute(
                    "SELECT user_id FROM profile_snapshots WHERE attempt_id IN (?, ?)",
                    (first_attempt["id"], second_attempt["id"]),
                )
            }
            saved_skills = {
                (row["user_id"], row["skill"]): (row["score"], row["level"])
                for row in connection.execute(
                    "SELECT user_id, skill, score, level FROM skill_scores WHERE user_id IN (?, ?)",
                    (first_id, second_id),
                )
            }
            saved_profiles = {
                row["user_id"]: json.loads(row["profile_json"])
                for row in connection.execute(
                    "SELECT user_id, profile_json FROM profile_snapshots WHERE attempt_id IN (?, ?)",
                    (first_attempt["id"], second_attempt["id"]),
                )
            }
        finally:
            connection.close()
        assert saved_snapshot_users == {first_id, second_id}
        for user_id, correct_counts, profile in (
            (first_id, first_counts, first_profile),
            (second_id, second_counts, second_profile),
        ):
            assert saved_profiles[user_id]["skills"] == profile["skills"]
            for skill, correct in correct_counts.items():
                expected_score = correct * 20
                expected_level = (
                    "strong" if expected_score >= 70 else "intermediate" if expected_score >= 40 else "beginner"
                )
                assert saved_skills[(user_id, skill)] == (expected_score, expected_level)

        assert first.get(f"/phase2/attempts/{second_attempt['id']}").status_code == 404
        assert second.get(f"/phase2/attempts/{first_attempt['id']}").status_code == 404
        assert second.get("/phase2/jobs/preferences").json()["preferences"] is None
        assert second.get(f"/phase2/profile?user_id={first_id}").json()["user_id"] == second_id

        for client, location in ((first, "Bengaluru"), (second, "Mysuru")):
            saved = client.put(
                "/phase2/jobs/preferences",
                json={"roles": ["Frontend Developer"], "keywords": "", "location": location, "level": "fresher"},
            )
            assert saved.status_code == 200, saved.text
            assert saved.json()["preferences"]["location"] == location

        first_jobs = first.post("/phase2/jobs/find")
        second_jobs = second.post("/phase2/jobs/find")
        assert first_jobs.status_code == second_jobs.status_code == 200
        first_result, second_result = first_jobs.json(), second_jobs.json()
        assert first_result["searched_for"] == "Searching for: Frontend Developer in Bengaluru, Fresher"
        assert second_result["searched_for"] == "Searching for: Frontend Developer in Mysuru, Fresher"
        assert first_result["jobs"] and second_result["jobs"]
        first_match = next(job for job in first_result["jobs"] if job["external_id"] == provider_job["external_id"])
        second_match = next(job for job in second_result["jobs"] if job["external_id"] == provider_job["external_id"])
        for match in (first_match, second_match):
            assert 0 <= match["fit"] <= 100
            assert match["matched_skills"]
            assert match["url"] == provider_job["url"]
        # Doc 04 §12.3: gaps need normalized role weight >= .10 and score / 60 < .75.
        # JavaScript and React each clear the weight threshold; 40 / 60 is below .75.
        first_expected_missing = ["JavaScript"]
        second_expected_missing = ["React"]
        assert first_match["missing_skills"] == first_expected_missing
        assert second_match["missing_skills"] == second_expected_missing
        assert first_match["fit"] != second_match["fit"]
        assert first_match["missing_skills"] != second_match["missing_skills"]
        assert second.get("/phase2/jobs/preferences").json()["preferences"]["location"] == "Mysuru"

        captured_at = datetime.now(UTC).isoformat()
        captured_date = datetime.fromisoformat(captured_at).date().isoformat()
        snapshot_path = tmp_path / "jobs_snapshot.json"
        snapshot_path.write_text(
            json.dumps(
                {
                    "captured_at": captured_at,
                    "jobs": [{**provider_job, "role": "Frontend Developer", "captured_at": captured_at}],
                }
            ),
            encoding="utf-8",
        )
        monkeypatch.setattr(jobs, "DEMO_SNAPSHOT_PATH", snapshot_path)
        monkeypatch.setenv("JOB_DEMO_MODE", "1")
        monkeypatch.setattr(jobs, "_search", lambda *_args, **_kwargs: pytest.fail("Demo mode called JSearch."))
        demo_response = first.post("/phase2/jobs/find")
        assert demo_response.status_code == 200, demo_response.text
        assert demo_response.json()["banner"] == (
            f"Saved real results captured on {captured_date}; ages as of {captured_date}. "
            "Snapshot reason: demo_mode. Match scores are calculated live for your profile."
        )
        assert demo_response.json()["source"] == "snapshot"
        assert demo_response.json()["snapshot_reason"] == "demo_mode"
        assert demo_response.json()["sample_data"] is False

        first_preferences = first.get("/phase2/jobs/preferences").json()["preferences"]
        assert first_preferences["location"] == "Bengaluru"
        assert second.get("/profile/me").json()["user_id"] == second_id
        assert second.get(f"/phase2/jobs/preferences?user_id={first_id}").json()["preferences"]["location"] == "Mysuru"

    reopened = database.connect_db()
    try:
        attempt_rows = reopened.execute(
            "SELECT user_id, status FROM attempts WHERE id IN (?, ?) ORDER BY user_id",
            (first_attempt["id"], second_attempt["id"]),
        ).fetchall()
        answer_rows = reopened.execute(
            """
            SELECT at.user_id, at.id AS attempt_id, COUNT(*) AS answer_count
            FROM answers AS a JOIN attempts AS at ON at.id = a.attempt_id
            WHERE at.id IN (?, ?) GROUP BY at.user_id, at.id ORDER BY at.user_id
            """,
            (first_attempt["id"], second_attempt["id"]),
        ).fetchall()
        snapshot_count = reopened.execute(
            "SELECT COUNT(*) FROM profile_snapshots WHERE attempt_id IN (?, ?)",
            (first_attempt["id"], second_attempt["id"]),
        ).fetchone()[0]
        skill_scores = {
            (row["user_id"], row["skill"]): (row["score"], row["level"])
            for row in reopened.execute(
                "SELECT user_id, skill, score, level FROM skill_scores WHERE user_id IN (?, ?)",
                (first_id, second_id),
            )
        }
        matched_user_count = reopened.execute(
            "SELECT COUNT(DISTINCT user_id) FROM match_results WHERE user_id IN (?, ?)",
            (first_id, second_id),
        ).fetchone()[0]
        preferences = {
            row["user_id"]: row["location"]
            for row in reopened.execute(
                "SELECT user_id, location FROM job_preferences WHERE user_id IN (?, ?)",
                (first_id, second_id),
            )
        }
    finally:
        reopened.close()
    assert [(row["user_id"], row["status"]) for row in attempt_rows] == [
        (first_id, "submitted"),
        (second_id, "submitted"),
    ]
    assert [(row["user_id"], row["attempt_id"], row["answer_count"]) for row in answer_rows] == [
        (first_id, first_attempt["id"], 25),
        (second_id, second_attempt["id"], 25),
    ]
    assert snapshot_count == 2
    assert preferences == {first_id: "Bengaluru", second_id: "Mysuru"}
    assert matched_user_count == 2
    for user_id, correct_counts in ((first_id, first_counts), (second_id, second_counts)):
        for skill, correct in correct_counts.items():
            expected_score = correct * 20
            expected_level = (
                "strong" if expected_score >= 70 else "intermediate" if expected_score >= 40 else "beginner"
            )
            assert skill_scores[(user_id, skill)] == (expected_score, expected_level)
