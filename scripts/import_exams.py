"""Validate and add exam definitions from the local YAML configuration."""

from __future__ import annotations

import json
import sys
from datetime import date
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
            name = str(section.get("name", "")).strip()
            topics = section.get("topics") or []
            if not isinstance(topics, list) or any(not str(topic).strip() for topic in topics):
                raise ValueError("MCQ section topics must be a list of non-empty names")
            normalized_section = {"type": "mcq", "skill": skill, "count": count}
            if name:
                normalized_section["name"] = name
            if topics:
                normalized_section["topics"] = [str(topic).strip() for topic in topics]
            normalized.append(normalized_section)
        elif section.get("type") == "coding":
            problems = section.get("problems")
            if not isinstance(problems, list) or not problems or not all(str(item).strip() for item in problems):
                raise ValueError("coding sections need one or more problem IDs")
            normalized_section = {"type": "coding", "problems": [str(item).strip() for item in problems]}
            name = str(section.get("name", "")).strip()
            if name:
                normalized_section["name"] = name
            normalized.append(normalized_section)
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
                    "available_on": str(item.get("available_on", "")).strip() or None,
                }
            )
            if normalized[-1]["available_on"]:
                date.fromisoformat(normalized[-1]["available_on"])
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
                existing = connection.execute(
                    "SELECT id, semester, duration_min, sections_json, available_on FROM exams WHERE title = ? LIMIT 1",
                    (item["title"],),
                ).fetchone()
                values = (item["semester"], item["duration_min"], sections_json, item["available_on"])
                if existing:
                    current = tuple(existing[key] for key in ("semester", "duration_min", "sections_json", "available_on"))
                    if current == values:
                        continue
                    has_attempts = connection.execute(
                        "SELECT 1 FROM attempts WHERE exam_id = ? LIMIT 1", (existing["id"],)
                    ).fetchone()
                    if has_attempts:
                        raise ValueError(f"Cannot change seeded exam {item['title']!r}; attempts already exist.")
                    connection.execute(
                        "UPDATE exams SET semester = ?, duration_min = ?, sections_json = ?, available_on = ? WHERE id = ?",
                        (*values, existing["id"]),
                    )
                    imported += 1
                else:
                    connection.execute(
                        "INSERT INTO exams (title, semester, duration_min, sections_json, available_on) VALUES (?, ?, ?, ?, ?)",
                        (item["title"], *values),
                    )
                    imported += 1
    finally:
        connection.close()
    print(f"Added {imported} exam definitions to app.db.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
