"""End-to-end user persistence checks against an isolated temporary SQLite DB."""

from __future__ import annotations

import json
import secrets
from pathlib import Path
from typing import Any

import bcrypt
import dotenv
import pytest
from fastapi.testclient import TestClient


def _unexpected_external_call(*_args: Any, **_kwargs: Any) -> Any:
    raise AssertionError("An external model or Adzuna call was not expected in this test.")


def _test_job_analysis(*_args: Any, **_kwargs: Any) -> dict[str, Any]:
    return {
        "role": "Test role",
        "fit": 80,
        "skills_used": 1,
        "skills_total": 1,
        "required_skills": ["DSA"],
        "strengths": ["DSA"],
        "gaps": [],
        "roadmap": [],
        "message": "Test-only deterministic result.",
    }


@pytest.fixture
def isolated_app(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> dict[str, Any]:
    """Import the app only after disabling dotenv and selecting a temp DB path."""
    database_path = (tmp_path / "phase2-user-persistence.sqlite3").resolve()
    project_database_path = (Path(__file__).resolve().parents[1] / "app.db").resolve()
    assert database_path != project_database_path

    monkeypatch.setenv("DB_PATH", str(database_path))
    monkeypatch.setenv("PYTHON_DOTENV_DISABLED", "1")
    # app.config imports this function; replace it before importing the app so
    # this test never reads the project .env file.
    monkeypatch.setattr(dotenv, "load_dotenv", lambda *_args, **_kwargs: False)

    from app import llm

    # Fail closed if a future change accidentally tries to use Ollama here.
    monkeypatch.setattr(llm, "chat", _unexpected_external_call)
    monkeypatch.setattr(llm, "embed", _unexpected_external_call)

    from app import db as database

    monkeypatch.setattr(database, "DB_PATH", database_path)

    from app.main import app
    from app.phase2 import jobs, routes
    from app.phase2.profile import load_profile

    # Fail closed if a future change accidentally tries to use Adzuna or an
    # LLM-backed route during this persistence test.
    monkeypatch.setattr(jobs, "ADZUNA_APP_ID", "")
    monkeypatch.setattr(jobs, "ADZUNA_APP_KEY", "")
    monkeypatch.setattr(jobs, "_search", _unexpected_external_call)
    monkeypatch.setattr(jobs.httpx, "get", _unexpected_external_call)
    monkeypatch.setattr(routes, "review_code", _unexpected_external_call)
    monkeypatch.setattr(routes, "analyze_job_description", _test_job_analysis)

    database.init_db()
    connection = database.connect_db()
    try:
        with connection:
            question_rows = [
                ("PERSIST-DSA-01", "Arrays", "easy", "Question one", "A"),
                ("PERSIST-DSA-02", "Arrays", "easy", "Question two", "B"),
                ("PERSIST-DSA-03", "Stacks", "medium", "Question three", "C"),
                ("PERSIST-DSA-04", "Stacks", "medium", "Question four", "D"),
                ("PERSIST-DSA-05", "Trees", "hard", "Question five", "A"),
            ]
            connection.executemany(
                """
                INSERT INTO questions (
                    id, skill, topic, difficulty, question,
                    option_a, option_b, option_c, option_d, correct, explanation
                ) VALUES (?, 'DSA', ?, ?, ?, 'Choice A', 'Choice B', 'Choice C',
                          'Choice D', ?, 'Test explanation')
                """,
                question_rows,
            )
            connection.execute(
                """
                INSERT INTO coding_problems
                    (id, title, statement, starter_code, function_name, difficulty, topic)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    "PERSIST-CODE-01",
                    "Identity",
                    "Return the supplied value.",
                    "def identity(value):\n    return value",
                    "identity",
                    "easy",
                    "Functions",
                ),
            )
            connection.executemany(
                """
                INSERT INTO test_cases (problem_id, input_json, expected_json, hidden)
                VALUES (?, ?, ?, ?)
                """,
                [
                    ("PERSIST-CODE-01", json.dumps([1]), json.dumps(1), 0),
                    ("PERSIST-CODE-01", json.dumps([2]), json.dumps(987654321), 1),
                ],
            )
            cursor = connection.execute(
                "INSERT INTO exams (title, semester, duration_min, sections_json) VALUES (?, ?, ?, ?)",
                (
                    "Persistence test exam",
                    5,
                    60,
                    json.dumps(
                        [
                            {"type": "mcq", "skill": "DSA", "count": 5, "name": "DSA"},
                            {"type": "coding", "problems": ["PERSIST-CODE-01"], "name": "Coding"},
                        ]
                    ),
                ),
            )
            exam_id = int(cursor.lastrowid)

            recruiter_password = f"Recruiter-{secrets.token_urlsafe(12)}"
            connection.execute(
                """
                INSERT INTO users (name, email, password_hash, role, created_at)
                VALUES (?, ?, ?, 'recruiter', '2026-10-17T00:00:00+00:00')
                """,
                (
                    "Test Recruiter",
                    "recruiter@example.invalid",
                    bcrypt.hashpw(recruiter_password.encode("utf-8"), bcrypt.gensalt(rounds=4)).decode("ascii"),
                ),
            )
    finally:
        connection.close()

    with (
        TestClient(app) as appu_client,
        TestClient(app) as bhavana_client,
        TestClient(app) as recruiter_client,
    ):
        yield {
            "appu": appu_client,
            "bhavana": bhavana_client,
            "recruiter": recruiter_client,
            "database": database,
            "database_path": database_path,
            "exam_id": exam_id,
            "recruiter_password": recruiter_password,
            "load_profile": load_profile,
        }


def test_exam_answers_profiles_and_recruiter_visibility_are_user_isolated(
    isolated_app: dict[str, Any],
) -> None:
    appu = isolated_app["appu"]
    bhavana = isolated_app["bhavana"]
    recruiter = isolated_app["recruiter"]
    database = isolated_app["database"]
    database_path: Path = isolated_app["database_path"]
    exam_id: int = isolated_app["exam_id"]

    appu_password = f"Appu-{secrets.token_urlsafe(12)}"
    bhavana_password = f"Bhavana-{secrets.token_urlsafe(12)}"
    appu_registration = appu.post(
        "/auth/register",
        json={
            "name": "Appu",
            "usn": "APP001",
            "email": "appu@example.invalid",
            "password": appu_password,
        },
    )
    bhavana_registration = bhavana.post(
        "/auth/register",
        json={
            "name": "Bhavana",
            "usn": "BHA001",
            "email": "bhavana@example.invalid",
            "password": bhavana_password,
        },
    )
    assert appu_registration.status_code == 201, appu_registration.text
    assert bhavana_registration.status_code == 201, bhavana_registration.text
    appu_id = appu_registration.json()["id"]
    bhavana_id = bhavana_registration.json()["id"]
    assert appu_id != bhavana_id

    appu_login = appu.post(
        "/auth/login",
        json={"identifier": "appu@example.invalid", "password": appu_password},
    )
    bhavana_login = bhavana.post(
        "/auth/login",
        json={"identifier": "bhavana@example.invalid", "password": bhavana_password},
    )
    assert appu_login.status_code == 200, appu_login.text
    assert bhavana_login.status_code == 200, bhavana_login.text
    assert appu.get("/auth/me").json()["id"] == appu_id
    assert bhavana.get("/auth/me").json()["id"] == bhavana_id

    # The session cookie meets the two flags required by Docs/08 section 2.
    cookie_header = appu_registration.headers.get("set-cookie", "").casefold()
    assert "httponly" in cookie_header
    assert "samesite=lax" in cookie_header

    connection = database.connect_db()
    try:
        password_hashes = {
            row["name"]: row["password_hash"]
            for row in connection.execute(
                "SELECT name, password_hash FROM users WHERE id IN (?, ?)",
                (appu_id, bhavana_id),
            )
        }
    finally:
        connection.close()
    assert password_hashes["Appu"].startswith(("$2a$", "$2b$", "$2y$"))
    assert password_hashes["Bhavana"].startswith(("$2a$", "$2b$", "$2y$"))
    assert appu_password not in password_hashes["Appu"]
    assert bhavana_password not in password_hashes["Bhavana"]

    appu_start = appu.post(f"/phase2/exams/{exam_id}/attempts")
    bhavana_start = bhavana.post(f"/phase2/exams/{exam_id}/attempts")
    assert appu_start.status_code == 201, appu_start.text
    assert bhavana_start.status_code == 201, bhavana_start.text
    appu_attempt = appu_start.json()
    bhavana_attempt = bhavana_start.json()
    assert appu_attempt["id"] != bhavana_attempt["id"]
    assert appu_attempt["exam_id"] == bhavana_attempt["exam_id"] == exam_id

    for attempt in (appu_attempt, bhavana_attempt):
        assert len(attempt["questions"]) == 5
        assert all("correct" not in question for question in attempt["questions"])
        assert all("explanation" not in question for question in attempt["questions"])
        coding_problem = attempt["coding_problems"][0]
        assert len(coding_problem["examples"]) == 1
        assert "987654321" not in json.dumps(attempt)

    connection = database.connect_db()
    try:
        correct_choices = {
            row["id"]: row["correct"]
            for row in connection.execute("SELECT id, correct FROM questions").fetchall()
        }
    finally:
        connection.close()

    for attempt, client, claimed_other_user in (
        (appu_attempt, appu, bhavana_id),
        (bhavana_attempt, bhavana, appu_id),
    ):
        for question in attempt["questions"]:
            right_choice = correct_choices[question["id"]]
            chosen = right_choice if client is appu else next(
                choice for choice in "ABCD" if choice != right_choice
            )
            response = client.post(
                f"/phase2/attempts/{attempt['id']}/answers",
                json={
                    "question_id": question["id"],
                    "chosen": chosen,
                    "user_id": claimed_other_user,
                },
            )
            assert response.status_code == 200, response.text
            assert response.json() == {"status": "saved"}

        submitted = client.post(f"/phase2/attempts/{attempt['id']}/submit")
        assert submitted.status_code == 200, submitted.text
        assert submitted.json()["total_questions"] == 5

    appu_profile_response = appu.get(f"/phase2/profile?user_id={bhavana_id}")
    bhavana_profile_response = bhavana.get(f"/phase2/profile?user_id={appu_id}")
    assert appu_profile_response.status_code == 200
    assert bhavana_profile_response.status_code == 200
    appu_profile = appu_profile_response.json()
    bhavana_profile = bhavana_profile_response.json()
    assert appu_profile["user_id"] == appu_id
    assert bhavana_profile["user_id"] == bhavana_id
    assert appu_profile["skills"]["DSA"]["score"] == 100
    assert bhavana_profile["skills"]["DSA"]["score"] == 0

    assert appu.get(f"/phase2/attempts/{bhavana_attempt['id']}").status_code == 404
    assert appu.get(f"/phase2/attempts/{bhavana_attempt['id']}/review").status_code == 404
    assert bhavana.get(f"/phase2/attempts/{appu_attempt['id']}").status_code == 404
    assert bhavana.get(f"/phase2/attempts/{appu_attempt['id']}/review").status_code == 404

    connection = database.connect_db()
    try:
        answer_rows = connection.execute(
            """
            SELECT u.id AS user_id, u.name, at.id AS attempt_id,
                   a.question_id, a.chosen, a.is_correct
            FROM answers AS a
            JOIN attempts AS at ON at.id = a.attempt_id
            JOIN users AS u ON u.id = at.user_id
            ORDER BY u.id, a.question_id
            """
        ).fetchall()
        score_rows = connection.execute(
            """
            SELECT user_id, skill, score, n, confidence, level
            FROM skill_scores WHERE skill = 'DSA' ORDER BY user_id
            """
        ).fetchall()
        snapshot_rows = connection.execute(
            "SELECT user_id, attempt_id, profile_json FROM profile_snapshots ORDER BY user_id"
        ).fetchall()
    finally:
        connection.close()

    assert len(answer_rows) == 10
    assert {row["name"] for row in answer_rows} == {"Appu", "Bhavana"}
    expected_attempt_ids = {
        appu_id: appu_attempt["id"],
        bhavana_id: bhavana_attempt["id"],
    }
    assert all(row["attempt_id"] == expected_attempt_ids[row["user_id"]] for row in answer_rows)
    assert {row["attempt_id"] for row in answer_rows if row["user_id"] == appu_id} == {appu_attempt["id"]}
    assert {row["attempt_id"] for row in answer_rows if row["user_id"] == bhavana_id} == {bhavana_attempt["id"]}
    assert all(row["is_correct"] == 1 for row in answer_rows if row["name"] == "Appu")
    assert all(row["is_correct"] == 0 for row in answer_rows if row["name"] == "Bhavana")
    scores = {row["user_id"]: dict(row) for row in score_rows}
    assert scores[appu_id]["score"] == 100
    assert scores[appu_id]["n"] == 5
    assert scores[appu_id]["confidence"] == "low"
    assert scores[bhavana_id]["score"] == 0
    assert scores[bhavana_id]["n"] == 5
    assert scores[bhavana_id]["confidence"] == "low"
    assert len(snapshot_rows) == 2
    assert {row["user_id"] for row in snapshot_rows} == {appu_id, bhavana_id}
    assert all(
        json.loads(row["profile_json"])["skills"]["DSA"]["score"]
        == (100 if row["user_id"] == appu_id else 0)
        for row in snapshot_rows
    )

    # Only Appu consents. The recruiter gets one summary and no answer fields.
    visibility = appu.patch("/phase2/recruiter-visibility", json={"visible": True})
    assert visibility.status_code == 200
    assert visibility.json() == {"recruiter_visible": True}
    recruiter_login = recruiter.post(
        "/auth/login",
        json={
            "identifier": "recruiter@example.invalid",
            "password": isolated_app["recruiter_password"],
        },
    )
    assert recruiter_login.status_code == 200, recruiter_login.text
    ranked = recruiter.post(
        "/phase2/recruiter/rank",
        json={
            "title": "Junior DSA role",
            "description": "A junior developer role requiring DSA problem solving and teamwork.",
        },
    )
    assert ranked.status_code == 200, ranked.text
    recruiter_result = ranked.json()
    assert recruiter_result["visible_candidates"] == 1
    assert [candidate["name"] for candidate in recruiter_result["candidates"]] == ["Appu"]
    for candidate in recruiter_result["candidates"]:
        assert not {"answers", "chosen", "correct", "question_id"} & candidate.keys()

    # All request connections have closed. Reopen SQLite and verify stored
    # answers, scores, and snapshots remain available.
    assert database.DB_PATH == database_path
    first_reopened_connection = database.connect_db()
    try:
        persisted_answer_count = first_reopened_connection.execute(
            "SELECT COUNT(*) FROM answers"
        ).fetchone()[0]
    finally:
        first_reopened_connection.close()

    second_reopened_connection = database.connect_db()
    try:
        persisted_attempts = second_reopened_connection.execute(
            "SELECT user_id, id, status FROM attempts ORDER BY user_id"
        ).fetchall()
        persisted_snapshots = second_reopened_connection.execute(
            "SELECT COUNT(*) FROM profile_snapshots"
        ).fetchone()[0]
    finally:
        second_reopened_connection.close()

    assert persisted_answer_count == 10
    assert persisted_snapshots == 2
    assert {(row["user_id"], row["status"]) for row in persisted_attempts} == {
        (appu_id, "submitted"),
        (bhavana_id, "submitted"),
    }
    reloaded_appu_profile = isolated_app["load_profile"](appu_id)
    reloaded_bhavana_profile = isolated_app["load_profile"](bhavana_id)
    assert reloaded_appu_profile["skills"]["DSA"] == appu_profile["skills"]["DSA"]
    assert reloaded_bhavana_profile["skills"]["DSA"] == bhavana_profile["skills"]["DSA"]


def test_post_exam_explanation_chat_is_locked_during_attempt(isolated_app: dict[str, Any]) -> None:
    appu = isolated_app["appu"]
    registered = appu.post(
        "/auth/register",
        json={
            "name": "Appu",
            "usn": "CHAT001",
            "email": "chat-appu@example.invalid",
            "password": f"Chat-{secrets.token_urlsafe(12)}",
        },
    )
    assert registered.status_code == 201, registered.text
    started = appu.post(f"/phase2/exams/{isolated_app['exam_id']}/attempts")
    assert started.status_code == 201, started.text
    question_id = started.json()["questions"][0]["id"]

    response = appu.post(
        "/phase2/chat/review",
        json={
            "attempt_id": started.json()["id"],
            "question_id": question_id,
            "message": "Explain the correct answer.",
        },
    )
    assert response.status_code == 403, response.text

