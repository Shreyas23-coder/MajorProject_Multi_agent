"""Add idempotent, clearly synthetic accounts and records for a local demo.

Set VTU_DEMO_<ACCOUNT>_PASSWORD variables to choose passwords. If a new
account has no configured password, this script generates one and prints it
once after the database transaction commits. Reruns never reset passwords.
"""

from __future__ import annotations

import json
import os
import secrets
import sys
from datetime import UTC, datetime
from pathlib import Path

# The standalone demo seeder must not load project-local secrets from .env.
os.environ["PYTHON_DOTENV_DISABLED"] = "1"
import dotenv

dotenv.load_dotenv = lambda *_args, **_kwargs: False

import bcrypt

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from app.db import connect_db, init_db
from app.phase2.grading import SKILLS, level_for

ACCOUNTS = (
    {"slug": "admin", "name": "VTU Demo Admin", "usn": "VTUDEMOADMIN", "email": "demo-admin@vtucompass.local", "role": "admin"},
    {"slug": "recruiter", "name": "Demo Recruiter", "usn": "VTUDEMORECRUITER", "email": "demo-recruiter@vtucompass.local", "role": "recruiter"},
    {"slug": "backend_strong", "name": "Demo Backend Student", "usn": "VTUDEMO001", "email": "demo-backend@vtucompass.local", "role": "student", "visible": True},
    {"slug": "frontend_strong", "name": "Demo Frontend Student", "usn": "VTUDEMO002", "email": "demo-frontend@vtucompass.local", "role": "student", "visible": True},
    {"slug": "data_strong", "name": "Demo Data Student", "usn": "VTUDEMO003", "email": "demo-data@vtucompass.local", "role": "student", "visible": True},
    {"slug": "cloud_strong", "name": "Demo Cloud Student", "usn": "VTUDEMO004", "email": "demo-cloud@vtucompass.local", "role": "student", "visible": True},
    {"slug": "weak_overall", "name": "Demo Developing Student", "usn": "VTUDEMO005", "email": "demo-developing@vtucompass.local", "role": "student", "visible": False},
)

SCORE_PROFILES = {
    "backend_strong": {"DSA": 75, "DBMS": 82, "OS": 68, "Networks": 65, "Aptitude": 72, "JavaScript": 70, "React": 58, "Backend": 90, "Cloud": 45, "AI": 55, "Coding": 80},
    "frontend_strong": {"DSA": 65, "DBMS": 55, "OS": 55, "Networks": 60, "Aptitude": 75, "JavaScript": 92, "React": 90, "Backend": 60, "Cloud": 45, "AI": 50, "Coding": 82},
    "data_strong": {"DSA": 70, "DBMS": 92, "OS": 52, "Networks": 50, "Aptitude": 84, "JavaScript": 55, "React": 45, "Backend": 60, "Cloud": 48, "AI": 90, "Coding": 77},
    "cloud_strong": {"DSA": 65, "DBMS": 65, "OS": 90, "Networks": 91, "Aptitude": 68, "JavaScript": 45, "React": 40, "Backend": 78, "Cloud": 94, "AI": 50, "Coding": 80},
    "weak_overall": {"DSA": 32, "DBMS": 35, "OS": 28, "Networks": 30, "Aptitude": 38, "JavaScript": 34, "React": 31, "Backend": 29, "Cloud": 25, "AI": 33, "Coding": 30},
}

DEMO_QUESTION = (
    "DEMO-SEED-001",
    "Networks",
    "TCP/IP basics",
    "easy",
    "Which TCP/IP layer is responsible for routing packets between networks?",
    "Application",
    "Internet",
    "Transport",
    "Network access",
    "B",
    "The Internet layer handles logical addressing and routing between networks.",
)
DEMO_EXAM_TITLE = "VTU Compass Demo Assessment"
DEMO_SECTIONS = [{"type": "mcq", "skill": "Networks", "count": 1, "name": "Computer Networks"}]

SAMPLE_JOBS = (
    {"external_id": "demo-seed-backend", "title": "Junior Backend Developer", "company": "Sample employer", "location": "Bengaluru (sample)", "snippet": "Sample listing mentioning backend APIs and SQL.", "url": "", "posted_at": "", "role_guess": "Backend Developer", "skill_hits_json": '["Backend", "DBMS"]'},
    {"external_id": "demo-seed-frontend", "title": "Junior Frontend Developer", "company": "Sample employer", "location": "Mysuru (sample)", "snippet": "Sample listing mentioning JavaScript and React.", "url": "", "posted_at": "", "role_guess": "Frontend Developer", "skill_hits_json": '["JavaScript", "React"]'},
    {"external_id": "demo-seed-data", "title": "Data Analyst Intern", "company": "Sample employer", "location": "Remote · India (sample)", "snippet": "Sample listing mentioning SQL and data analysis.", "url": "", "posted_at": "", "role_guess": "Data Analyst", "skill_hits_json": '["DBMS", "Aptitude"]'},
)


def _ensure_account(connection, spec: dict, now: str) -> tuple[int, str | None]:
    by_email = connection.execute(
        "SELECT id, role FROM users WHERE lower(email) = lower(?)", (spec["email"],)
    ).fetchone()
    by_usn = connection.execute(
        "SELECT id, role FROM users WHERE lower(usn) = lower(?)", (spec["usn"],)
    ).fetchone()
    if by_email and by_usn and by_email["id"] != by_usn["id"]:
        raise ValueError(f"Demo account identity collision for {spec['slug']}.")
    existing = by_email or by_usn
    generated_password = None
    if existing:
        if existing["role"] != spec["role"]:
            raise ValueError(f"Existing demo account {spec['slug']} has a different role; it was left unchanged.")
        user_id = int(existing["id"])
    else:
        environment_key = f"VTU_DEMO_{spec['slug'].upper()}_PASSWORD"
        password = os.environ.get(environment_key, "").strip()
        if not password:
            password = secrets.token_urlsafe(24)
            generated_password = password
        encoded = password.encode("utf-8")
        if len(encoded) < 10 or len(encoded) > 72:
            raise ValueError(f"{environment_key} must be between 10 and 72 UTF-8 bytes.")
        password_hash = bcrypt.hashpw(encoded, bcrypt.gensalt()).decode("ascii")
        cursor = connection.execute(
            """INSERT INTO users (usn, name, email, password_hash, role, created_at)
               VALUES (?, ?, ?, ?, ?, ?)""",
            (spec["usn"], spec["name"], spec["email"], password_hash, spec["role"], now),
        )
        user_id = int(cursor.lastrowid)

    if spec["role"] == "student":
        connection.execute(
            """INSERT OR IGNORE INTO students (user_id, semester, branch, recruiter_visible)
               VALUES (?, 5, 'CSE', ?)""",
            (user_id, int(bool(spec.get("visible")))),
        )
        for skill in SKILLS:
            score = SCORE_PROFILES[spec["slug"]][skill]
            connection.execute(
                """INSERT OR IGNORE INTO skill_scores
                   (user_id, skill, score, n, confidence, level, updated_at)
                   VALUES (?, ?, ?, 10, 'medium', ?, ?)""",
                (user_id, skill, score, level_for(score), now),
            )
    return user_id, generated_password


def _ensure_demo_question_and_exam(connection) -> None:
    question_id = DEMO_QUESTION[0]
    row = connection.execute(
        """SELECT skill, topic, difficulty, question, option_a, option_b, option_c,
                  option_d, correct, explanation FROM questions WHERE id = ?""",
        (question_id,),
    ).fetchone()
    if row and tuple(row) != DEMO_QUESTION[1:]:
        raise ValueError(f"Existing sample question {question_id} differs; it was left unchanged.")
    connection.execute(
        """INSERT OR IGNORE INTO questions
           (id, skill, topic, difficulty, question, option_a, option_b, option_c, option_d, correct, explanation)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        DEMO_QUESTION,
    )

    sections_json = json.dumps(DEMO_SECTIONS, ensure_ascii=False, separators=(",", ":"))
    existing_exam = connection.execute(
        "SELECT id, semester, duration_min, sections_json FROM exams WHERE title = ? LIMIT 1",
        (DEMO_EXAM_TITLE,),
    ).fetchone()
    if existing_exam:
        try:
            same_sections = json.loads(existing_exam["sections_json"]) == DEMO_SECTIONS
        except (TypeError, json.JSONDecodeError):
            same_sections = False
        if (existing_exam["semester"], existing_exam["duration_min"], same_sections) != (5, 15, True):
            raise ValueError("Existing sample exam differs from the demo definition; it was left unchanged.")
    else:
        connection.execute(
            "INSERT INTO exams (title, semester, duration_min, sections_json) VALUES (?, 5, 15, ?)",
            (DEMO_EXAM_TITLE, sections_json),
        )


def _ensure_sample_jobs(connection, now: str) -> None:
    cached_records = []
    for item in SAMPLE_JOBS:
        connection.execute(
            """INSERT OR IGNORE INTO jobs
               (source, external_id, title, company, location, snippet, url, posted_at,
                role_guess, skill_hits_json, fetched_at)
               VALUES ('sample', ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                item["external_id"], item["title"], item["company"], item["location"],
                item["snippet"], item["url"], item["posted_at"], item["role_guess"],
                item["skill_hits_json"], now,
            ),
        )
        cached_records.append({"source": "sample", **item})
    connection.execute(
        """INSERT OR IGNORE INTO job_cache (cache_key, response_json, fetched_at)
           VALUES ('demo-sample-jobs-v1', ?, ?)""",
        (json.dumps(cached_records, ensure_ascii=False), now),
    )


def main() -> int:
    init_db()
    now = datetime.now(UTC).isoformat()
    generated_credentials: list[tuple[str, str, str]] = []
    connection = connect_db()
    try:
        with connection:
            for spec in ACCOUNTS:
                user_id, generated = _ensure_account(connection, spec, now)
                if generated:
                    generated_credentials.append((spec["role"], spec["email"], generated))
            _ensure_demo_question_and_exam(connection)
            _ensure_sample_jobs(connection, now)
    finally:
        connection.close()

    print("Demo data is ready: 1 admin, 1 recruiter, 5 students, 1 exam, and 3 labeled sample jobs.")
    if generated_credentials:
        print("Generated one-time passwords for newly created accounts (save them now; reruns will not show them):")
        for role, email, password in generated_credentials:
            print(f"{role} {email}: {password}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
