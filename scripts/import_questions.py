"""Validate and import the human-reviewed Phase 2 CSV question bank."""

from __future__ import annotations

import csv
import sys
from collections import Counter
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from app.db import connect_db, init_db
from app.phase2.grading import DIFFICULTY_WEIGHT, SKILLS

CSV_PATH = PROJECT_ROOT / "Data" / "QuestionBank" / "questions.csv"
EXHIBITION_CSV_PATH = PROJECT_ROOT / "Data" / "QuestionBank" / "exhibition_questions.csv"
FIELDS = (
    "id",
    "skill",
    "topic",
    "difficulty",
    "question",
    "option_a",
    "option_b",
    "option_c",
    "option_d",
    "correct",
    "explanation",
)


def main() -> int:
    if not CSV_PATH.is_file():
        print(f"Question bank not found: {CSV_PATH}", file=sys.stderr)
        print("Add human-written questions to this CSV; this importer does not generate questions.")
        return 1

    errors: list[str] = []
    rows: list[dict[str, str]] = []
    seen: set[str] = set()
    for csv_path in (CSV_PATH, EXHIBITION_CSV_PATH):
        if not csv_path.is_file():
            continue
        with csv_path.open("r", encoding="utf-8-sig", newline="") as handle:
            reader = csv.DictReader(handle)
            missing_headers = [field for field in FIELDS if field not in (reader.fieldnames or [])]
            if missing_headers:
                print(f"{csv_path.name} is missing columns: {', '.join(missing_headers)}", file=sys.stderr)
                return 1

            for line_number, raw in enumerate(reader, start=2):
                row = {field: (raw.get(field) or "").strip() for field in FIELDS}
                identity = row["id"]
                if not identity:
                    errors.append(f"{csv_path.name} line {line_number}: id is required.")
                elif identity in seen:
                    errors.append(f"{csv_path.name} line {line_number}: duplicate id {identity!r}.")
                seen.add(identity)

                for field in FIELDS:
                    if not row[field]:
                        errors.append(f"{csv_path.name} line {line_number}: {field} is required.")
                if row["skill"] not in SKILLS:
                    errors.append(f"{csv_path.name} line {line_number}: unknown skill {row['skill']!r}.")
                if row["difficulty"].lower() not in DIFFICULTY_WEIGHT:
                    errors.append(f"{csv_path.name} line {line_number}: difficulty must be easy, medium, or hard.")
                if row["correct"].upper() not in {"A", "B", "C", "D"}:
                    errors.append(f"{csv_path.name} line {line_number}: correct must be A, B, C, or D.")
                rows.append(row)

    if errors:
        print("Question bank validation failed:", file=sys.stderr)
        for error in errors:
            print(f"- {error}", file=sys.stderr)
        return 1
    if not rows:
        print("Question bank CSV contains no question rows.", file=sys.stderr)
        return 1

    counts = Counter((row["skill"], row["difficulty"].lower()) for row in rows)
    print(f"Validated {len(rows)} human-written questions:")
    for skill in SKILLS:
        detail = ", ".join(
            f"{difficulty}={counts[(skill, difficulty)]}"
            for difficulty in DIFFICULTY_WEIGHT
        )
        print(f"  {skill}: {sum(counts[(skill, difficulty)] for difficulty in DIFFICULTY_WEIGHT)} ({detail})")

    init_db()
    connection = connect_db()
    try:
        existing = {
            row["id"]: tuple(row[field] for field in FIELDS[1:])
            for row in connection.execute("SELECT * FROM questions").fetchall()
        }
        conflicts = [
            row["id"]
            for row in rows
            if row["id"] in existing
            and existing[row["id"]]
            != tuple(row[field] for field in FIELDS[1:])
        ]
        if conflicts:
            print(
                "Import stopped; existing question IDs have different content: "
                + ", ".join(conflicts),
                file=sys.stderr,
            )
            return 1

        with connection:
            connection.executemany(
                """
                INSERT OR IGNORE INTO questions (
                    id, skill, topic, difficulty, question,
                    option_a, option_b, option_c, option_d, correct, explanation
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                [
                    (
                        row["id"], row["skill"], row["topic"], row["difficulty"].lower(),
                        row["question"], row["option_a"], row["option_b"], row["option_c"],
                        row["option_d"], row["correct"].upper(), row["explanation"],
                    )
                    for row in rows
                ],
            )
    finally:
        connection.close()

    print(f"Imported or confirmed {len(rows)} questions in app.db.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
