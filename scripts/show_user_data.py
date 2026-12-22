"""Display a small, read-only view of local user-owned Phase 2 records."""

from __future__ import annotations

import os
import sqlite3
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]


def _database_path() -> Path:
    configured = os.environ.get("DB_PATH", "").strip()
    path = Path(configured) if configured else PROJECT_ROOT / "app.db"
    return path.resolve()


def _connect_read_only(path: Path) -> sqlite3.Connection:
    uri = path.as_uri() + "?mode=ro"
    connection = sqlite3.connect(uri, uri=True, timeout=5)
    connection.row_factory = sqlite3.Row
    return connection


def main() -> int:
    path = _database_path()
    if not path.is_file():
        print("No local database file was found. Start the app or run its approved seed command first.")
        return 1

    try:
        connection = _connect_read_only(path)
    except sqlite3.Error:
        print("Could not open the local database in read-only mode.")
        return 1

    try:
        tables = {
            row["name"]
            for row in connection.execute(
                "SELECT name FROM sqlite_master WHERE type = 'table'"
            )
        }
        print("VTU Compass local data (read-only; passwords and code are not shown)")
        print(f"Database file: {path}")

        for table in ("users", "students", "attempts", "answers", "skill_scores", "profile_snapshots", "job_preferences", "match_results"):
            if table in tables:
                count = connection.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
                print(f"{table}: {count} rows")
            else:
                print(f"{table}: table not present")

        if {"attempts", "users", "exams"}.issubset(tables):
            rows = connection.execute(
                """SELECT at.id, u.name, u.usn, e.title AS exam_title,
                          at.status, at.started_at, at.submitted_at
                   FROM attempts AS at
                   JOIN users AS u ON u.id = at.user_id
                   JOIN exams AS e ON e.id = at.exam_id
                   ORDER BY at.id DESC LIMIT 20"""
            ).fetchall()
            print("\nRecent exam attempts:")
            if not rows:
                print("  No attempts saved yet.")
            for row in rows:
                print(
                    f"  attempt={row['id']} user={row['name']} ({row['usn']}) "
                    f"exam={row['exam_title']} status={row['status']} "
                    f"started={row['started_at']} submitted={row['submitted_at'] or 'not submitted'}"
                )

        if {"answers", "attempts", "users"}.issubset(tables):
            rows = connection.execute(
                """SELECT u.name, u.usn, at.id AS attempt_id, a.question_id,
                          a.chosen, a.is_correct, a.answered_at
                   FROM answers AS a
                   JOIN attempts AS at ON at.id = a.attempt_id
                   JOIN users AS u ON u.id = at.user_id
                   ORDER BY a.answered_at DESC, at.id DESC LIMIT 30"""
            ).fetchall()
            print("\nSaved exam answers (answers.attempt_id → attempts.user_id):")
            if not rows:
                print("  No exam answers saved yet.")
            for row in rows:
                correct = "not graded" if row["is_correct"] is None else str(bool(row["is_correct"]))
                print(
                    f"  user={row['name']} ({row['usn']}) attempt={row['attempt_id']} "
                    f"question={row['question_id']} chosen={row['chosen']} correct={correct} "
                    f"answered={row['answered_at']}"
                )
    except sqlite3.Error:
        print("The local database schema could not be read. No data was changed.")
        return 1
    finally:
        connection.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
