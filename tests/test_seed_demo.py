"""The exhibition seeder is additive, isolated, and safe to rerun."""

from __future__ import annotations

import bcrypt

from app import db as database
from app.phase2.profile import load_profile
from scripts import seed_demo


def test_demo_seed_is_idempotent_and_exposes_synthetic_profiles(
    monkeypatch, capsys
) -> None:
    for spec in seed_demo.ACCOUNTS:
        monkeypatch.delenv(f"VTU_DEMO_{spec['slug'].upper()}_PASSWORD", raising=False)
    generated_password = "OnlyForThisSeedTest_Password123"
    monkeypatch.setattr(seed_demo.secrets, "token_urlsafe", lambda _size: generated_password)

    assert seed_demo.main() == 0
    first_output = capsys.readouterr().out
    assert generated_password in first_output
    assert first_output.count(": " + generated_password) == len(seed_demo.ACCOUNTS)

    connection = database.connect_db()
    try:
        first_counts = {
            "users": connection.execute("SELECT COUNT(*) FROM users").fetchone()[0],
            "students": connection.execute("SELECT COUNT(*) FROM students").fetchone()[0],
            "scores": connection.execute("SELECT COUNT(*) FROM skill_scores").fetchone()[0],
            "questions": connection.execute("SELECT COUNT(*) FROM questions").fetchone()[0],
            "exams": connection.execute("SELECT COUNT(*) FROM exams").fetchone()[0],
            "sample_jobs": connection.execute("SELECT COUNT(*) FROM jobs WHERE source = 'sample'").fetchone()[0],
            "job_cache": connection.execute("SELECT COUNT(*) FROM job_cache").fetchone()[0],
        }
        backend = connection.execute(
            "SELECT id, password_hash FROM users WHERE email = ?",
            ("demo-backend@vtucompass.local",),
        ).fetchone()
        consent = {
            row["usn"]: row["recruiter_visible"]
            for row in connection.execute(
                """SELECT u.usn, s.recruiter_visible FROM users AS u
                   JOIN students AS s ON s.user_id = u.id
                   WHERE u.usn LIKE 'VTUDEMO%'"""
            )
        }
    finally:
        connection.close()

    assert first_counts == {
        "users": 7,
        "students": 5,
        "scores": 55,
        "questions": 1,
        "exams": 1,
        "sample_jobs": 3,
        "job_cache": 1,
    }
    assert bcrypt.checkpw(generated_password.encode(), backend["password_hash"].encode())
    assert consent["VTUDEMO001"] == 1
    assert consent["VTUDEMO005"] == 0
    assert load_profile(backend["id"])["skills"]["Backend"]["score"] == 90

    assert seed_demo.main() == 0
    second_output = capsys.readouterr().out
    assert generated_password not in second_output
    connection = database.connect_db()
    try:
        second_counts = {
            "users": connection.execute("SELECT COUNT(*) FROM users").fetchone()[0],
            "students": connection.execute("SELECT COUNT(*) FROM students").fetchone()[0],
            "scores": connection.execute("SELECT COUNT(*) FROM skill_scores").fetchone()[0],
            "questions": connection.execute("SELECT COUNT(*) FROM questions").fetchone()[0],
            "exams": connection.execute("SELECT COUNT(*) FROM exams").fetchone()[0],
            "sample_jobs": connection.execute("SELECT COUNT(*) FROM jobs WHERE source = 'sample'").fetchone()[0],
            "job_cache": connection.execute("SELECT COUNT(*) FROM job_cache").fetchone()[0],
        }
    finally:
        connection.close()
    assert second_counts == first_counts
