"""Validate and add exam definitions from the local YAML configuration."""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from app.db import connect_db, init_db
from app.phase2.grading import SKILLS

EXAMS_PATH = PROJECT_ROOT / "Data" / "Config" / "exams.yaml"


def validate_sections(sections: Any) -> list[dict[str, Any]]:
    if not isinstance(sections, list) or not sections:
        raise ValueError("sections must be a non-empty list")
    normalized = []
    for section in sections:
        if not isinstance(section, dict):
            raise ValueError("each section must be a mapping")
        if section.get("type") == "mcq":
            skill = str(section.get("skill", ""))
            count = section.get("count")
            if skill not in SKILLS:
                raise ValueError(f"unknown MCQ skill: {skill!r}")
            if not isinstance(count, int) or count < 1:
                raise ValueError("MCQ section count must be a positive integer")
            normalized.append({"type": "mcq", "skill": skill, "count": count})
        elif section.get("type") == "coding":
            problems = section.get("problems")
            if not isinstance(problems, list) or not problems or not all(str(item).strip() for item in problems):
                raise ValueError("coding sections need one or more problem IDs")
            normalized.append({"type": "coding", "problems": [str(item).strip() for item in problems]})
        else:
            raise ValueError(f"unsupported section type: {section.get('type')!r}")
    return normalized


def main() -> int:
    if not EXAMS_PATH.is_file():
        print(f"Exam definitions not found: {EXAMS_PATH}", file=sys.stderr)
        print("Copy exams.yaml.example to exams.yaml, then update its sections.")
        return 1
    try:
        import yaml
    except ImportError:
        print("Missing approved dependency PyYAML; use the project lock file.", file=sys.stderr)
        return 2

    try:
        raw = yaml.safe_load(EXAMS_PATH.read_text(encoding="utf-8")) or {}
        definitions = raw.get("exams") if isinstance(raw, dict) else None
        if not isinstance(definitions, list) or not definitions:
            raise ValueError("top-level YAML must contain a non-empty exams list")
        normalized = []
        seen_titles: set[str] = set()
        for index, item in enumerate(definitions, start=1):
            if not isinstance(item, dict):
                raise ValueError(f"exam {index} must be a mapping")
            title = str(item.get("title", "")).strip()
            duration = item.get("duration_min")
            if not title or not isinstance(duration, int) or duration < 1:
                raise ValueError(f"exam {index} needs a title and positive duration_min")
            if title.casefold() in seen_titles:
                raise ValueError(f"duplicate exam title: {title}")
            seen_titles.add(title.casefold())
            sections = validate_sections(item.get("sections"))
            normalized.append(
                {
                    "title": title,
                    "semester": item.get("semester"),
                    "duration_min": duration,
                    "sections": sections,
                }
            )
    except (OSError, UnicodeError, ValueError, yaml.YAMLError) as exc:
        print(f"Exam configuration is invalid: {exc}", file=sys.stderr)
        return 1

    init_db()
    connection = connect_db()
    imported = 0
    try:
        with connection:
            for item in normalized:
                sections_json = json.dumps(item["sections"], ensure_ascii=False)
                exists = connection.execute(
                    "SELECT 1 FROM exams WHERE title = ? AND sections_json = ? LIMIT 1",
                    (item["title"], sections_json),
                ).fetchone()
                if exists:
                    continue
                connection.execute(
                    "INSERT INTO exams (title, semester, duration_min, sections_json) VALUES (?, ?, ?, ?)",
                    (item["title"], item["semester"], item["duration_min"], sections_json),
                )
                imported += 1
    finally:
        connection.close()
    print(f"Added {imported} exam definitions to app.db.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
