import json
from collections import Counter

import app.db as database
from app.phase2 import exam as exam_service
from app.phase2.routes import list_exams
from scripts.seed_exhibition_exams import main as seed_exhibition_exams


EXPECTED = {
    "Full Stack Developer Assessment": (90, 35, 7),
    "Computer Networks Mock": (45, 20, 3),
    "DBMS Comprehensive": (60, 30, 4),
    "Operating Systems Drill": (30, 15, 2),
    "Aptitude Sprint": (20, 15, 1),
    "Coding Challenge": (75, 12, 3),
}


def test_exhibition_seed_is_additive_idempotent_and_starts_named_sections(monkeypatch, tmp_path):
    monkeypatch.setattr(database, "DB_PATH", tmp_path / "exhibition.db")
    assert seed_exhibition_exams() == 0
    assert seed_exhibition_exams() == 0

    connection = database.connect_db()
    try:
        rows = connection.execute(
            "SELECT id, title, duration_min, sections_json, available_on FROM exams WHERE active = 1 ORDER BY id"
        ).fetchall()
        by_title = {row["title"]: row for row in rows}
        assert len(rows) == 7
        assert set(by_title) == {*EXPECTED, "VTU Compass Skills Starter"}

        for title, (duration, question_count, section_count) in EXPECTED.items():
            row = by_title[title]
            sections = json.loads(row["sections_json"])
            assert row["duration_min"] == duration
            assert len(sections) == section_count
            assert sum(section.get("count", 0) for section in sections) == question_count
            assert all(section.get("name") for section in sections)
            for section in sections:
                topics = section.get("topics") or []
                if topics:
                    placeholders = ", ".join("?" for _ in topics)
                    available = connection.execute(
                        f"SELECT COUNT(*) FROM questions WHERE active = 1 AND skill = ? AND topic IN ({placeholders})",
                        (section["skill"], *topics),
                    ).fetchone()[0]
                else:
                    available = connection.execute(
                        "SELECT COUNT(*) FROM questions WHERE active = 1 AND skill = ?",
                        (section["skill"],),
                    ).fetchone()[0]
                assert available >= section["count"]

        with connection:
            cursor = connection.execute(
                "INSERT INTO users (name, password_hash, role, created_at) VALUES (?, ?, ?, ?)",
                ("Exhibition Student", "test-only", "student", "2026-10-16T00:00:00+00:00"),
            )
            user_id = int(cursor.lastrowid)
            connection.execute("INSERT INTO students (user_id) VALUES (?)", (user_id,))
    finally:
        connection.close()

    started = {}
    for title in EXPECTED:
        attempt = exam_service.start_attempt(user_id, by_title[title]["id"])
        _, expected_questions, expected_sections = EXPECTED[title]
        assert len(attempt["questions"]) == expected_questions
        assert len({question["section_name"] for question in attempt["questions"]}) == expected_sections
        expected_by_section = {
            section["name"]: section["count"]
            for section in json.loads(by_title[title]["sections_json"])
        }
        assert Counter(question["section_name"] for question in attempt["questions"]) == expected_by_section
        started[title] = attempt

    aptitude_attempt = started["Aptitude Sprint"]
    connection = database.connect_db()
    try:
        answer_keys = {
            row["id"]: row["correct"]
            for row in connection.execute("SELECT id, correct FROM questions").fetchall()
        }
    finally:
        connection.close()
    for question in aptitude_attempt["questions"]:
        exam_service.save_answer(user_id, aptitude_attempt["id"], question["id"], answer_keys[question["id"]])
    exam_service.submit_attempt(user_id, aptitude_attempt["id"])

    api_rows = list_exams({"id": user_id})
    api_by_title = {row["title"]: row for row in api_rows}
    assert [row["title"] for row in api_rows][-1] == "VTU Compass Skills Starter"
    assert api_by_title["Aptitude Sprint"]["best_score"] == 100
    for title, (duration, question_count, section_count) in EXPECTED.items():
        row = api_by_title[title]
        assert (row["duration_min"], row["question_count"], row["section_count"]) == (
            duration,
            question_count,
            section_count,
        )
