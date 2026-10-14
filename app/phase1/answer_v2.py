"""Pure helpers for the optional, structured Phase 1 answer pipeline."""

from __future__ import annotations

import re
from collections.abc import Mapping, Sequence
from typing import Any

VALID_MODES = {"short", "explain", "exam", "compare"}
VALID_MARKS = {2, 5, 10}
MAX_CONTEXT_CHARS = 10_000
MAX_CONTEXT_CHUNKS = 12

_COMPARE = re.compile(
    r"\b(?:differences?\s+between|differentiate|distinguished|distinguish|differ|compare|versus|vs\.?)\b",
    re.IGNORECASE,
)
_SHORT = re.compile(r"\b(?:what\s+is|define|in\s+one\s+line|one[- ]line\s+definition)\b", re.I)
_EXAM = re.compile(r"\b(?:write\s+(?:a\s+)?(?:short\s+)?note|discuss)\b", re.I)
_MARKS = re.compile(r"\b(2|5|10)\s*[- ]?\s*marks?\b", re.I)
_ENTITY_STOP = re.compile(
    r"\b(?:distinguished|differentiate|differ|for\s+\d+\s*marks?|in\s+\d+\s*marks?|as\s+an?\s+exam\s+answer|in\s+terms\s+of|based\s+on|by)\b.*$",
    re.I,
)
_NUMBER = re.compile(r"\b\d+(?:\.\d+)?(?:\s?%|\s?(?:kb|mb|gb|ms|s|hz))?\b", re.I)
_ACRONYM = re.compile(r"\b[A-Z][A-Z0-9]{1,}(?:[-/][A-Z0-9]+)*\b")


def select_mode(
    query: str,
    *,
    requested_mode: Any = None,
    requested_marks: Any = None,
    planner_mode: Any = None,
    planner_marks: Any = None,
) -> tuple[str, int | None]:
    """Select a mode from an explicit UI choice, simple rules, then the planner."""
    rule_mode: str | None = None
    if _COMPARE.search(query):
        rule_mode = "compare"
    else:
        mark_match = _MARKS.search(query)
        if mark_match or _EXAM.search(query):
            rule_mode = "exam"
        elif _SHORT.search(query):
            rule_mode = "short"

    candidate = requested_mode if isinstance(requested_mode, str) and requested_mode in VALID_MODES else rule_mode
    if candidate is None:
        candidate = planner_mode if isinstance(planner_mode, str) and planner_mode in VALID_MODES else "explain"

    marks: int | None = None
    for value in (requested_marks, _mark_from_query(query), planner_marks):
        try:
            parsed = int(value) if value is not None else None
        except (TypeError, ValueError):
            parsed = None
        if parsed in VALID_MARKS:
            marks = parsed
            break
    if candidate not in {"exam", "compare"}:
        marks = None
    return candidate, marks


def _mark_from_query(query: str) -> int | None:
    match = _MARKS.search(query)
    return int(match.group(1)) if match else None


def _clean_entity(value: str) -> str:
    value = _ENTITY_STOP.sub("", value).strip(" \t\r\n.,:;!?()[]{}\"'")
    value = re.sub(r"^(?:the\s+)+", "", value, flags=re.I)
    value = re.sub(r"\s+", " ", value)
    return value[:80].strip()


def compare_entities(query: str, planner_entities: Any = None) -> list[str]:
    """Extract two short comparison terms where the question wording allows it."""
    lowered = query.strip()
    candidates: list[str] = []

    between = re.search(
        r"\bbetween\s+(.+?)\s+\band\b\s+(.+?)(?:\?|$)", lowered, re.I
    )
    versus = re.search(r"(.+?)\s+\bvs\.?\s+(.+?)(?:\?|$)", lowered, re.I)
    compare = re.search(r"\bcompare\s+(.+?)\s+\band\b\s+(.+?)(?:\?|$)", lowered, re.I)
    distinguished = re.search(
        r"\b(?:how\s+(?:are|do|does)\s+)?(.+?)\s+\band\b\s+(.+?)\s+distinguish(?:ed)?\b",
        lowered,
        re.I,
    )
    match = between or versus or compare or distinguished
    if match:
        candidates = [_clean_entity(match.group(1)), _clean_entity(match.group(2))]

    if len(candidates) != 2 and isinstance(planner_entities, list):
        candidates = [
            _clean_entity(value)
            for value in planner_entities
            if isinstance(value, str) and _clean_entity(value)
        ][:2]

    unique: list[str] = []
    for candidate in candidates:
        if candidate and candidate.casefold() not in {item.casefold() for item in unique}:
            unique.append(candidate)
    return unique[:2]


def make_sub_queries(
    *,
    mode: str,
    topic: str,
    rewritten_query: str,
    entities: Sequence[str] = (),
    planner_queries: Any = None,
) -> list[str]:
    """Build a small, bounded set of focused retrieval queries."""
    if isinstance(planner_queries, list):
        supplied = [
            value.strip()
            for value in planner_queries
            if isinstance(value, str) and value.strip()
        ][:3]
        if supplied:
            return list(dict.fromkeys(supplied))

    if mode == "compare" and len(entities) >= 2:
        first, second = entities[:2]
        generated = [
            f"{first} definition and characteristics",
            f"{second} definition and characteristics",
            f"{first} {second} differences comparison",
        ]
    else:
        generated = [rewritten_query.strip() or topic.strip()]
        if topic.strip() and topic.casefold() not in generated[0].casefold():
            generated.append(f"{topic.strip()} key points and definition")
    return list(dict.fromkeys(value for value in generated if value))[:3]


def merge_chunk_hits(hit_lists: Sequence[Sequence[Mapping[str, Any]]]) -> list[dict[str, Any]]:
    """Merge search results by stored chunk id, keeping the nearest distance."""
    merged: dict[str, dict[str, Any]] = {}
    for hits in hit_lists:
        for hit in hits:
            chunk_id = str(hit.get("id", ""))
            if not chunk_id:
                continue
            candidate = dict(hit)
            candidate["distance"] = float(candidate.get("distance", 1.0))
            if chunk_id not in merged or candidate["distance"] < merged[chunk_id]["distance"]:
                merged[chunk_id] = candidate
    return sorted(merged.values(), key=lambda item: (item["distance"], str(item["id"])))


def limit_context_chunks(
    chunks: Sequence[Mapping[str, Any]],
    *,
    max_chars: int = MAX_CONTEXT_CHARS,
    max_chunks: int = MAX_CONTEXT_CHUNKS,
) -> list[dict[str, Any]]:
    """Keep whole chunks in rank order within a conservative context budget."""
    selected: list[dict[str, Any]] = []
    used = 0
    for raw in chunks:
        if len(selected) >= max_chunks:
            break
        chunk = dict(raw)
        document = str(chunk.get("document", ""))
        metadata = chunk.get("metadata", {})
        label = " ".join(
            str(metadata.get(key) or "") for key in ("subject", "file", "page", "heading")
        )
        cost = len(document) + len(label) + 64
        if selected and used + cost > max_chars:
            continue
        if cost > max_chars:
            allowance = max(1, max_chars - len(label) - 64)
            chunk["document"] = document[:allowance]
            chunk["truncated_for_context"] = True
            cost = len(chunk["document"]) + len(label) + 64
        selected.append(chunk)
        used += cost
        if used >= max_chars:
            break
    return selected


def number_and_acronym_tokens(value: str) -> tuple[tuple[str, ...], tuple[str, ...]]:
    """Tokens that a safe wording rewrite must preserve exactly."""
    numbers = tuple(match.group(0).casefold() for match in _NUMBER.finditer(value))
    acronyms = tuple(match.group(0) for match in _ACRONYM.finditer(value))
    return numbers, acronyms


def pedagogy_structure_matches(before: Mapping[str, Any], after: Mapping[str, Any]) -> bool:
    """Reject rewrites that change structure, citations, numbers, or acronyms."""
    before_sections = before.get("sections", [])
    after_sections = after.get("sections")
    if (
        not isinstance(before_sections, list)
        or not isinstance(after_sections, list)
        or len(before_sections) != len(after_sections)
    ):
        return False
    if not isinstance(before.get("summary", ""), str) or not isinstance(after.get("summary", ""), str):
        return False
    if number_and_acronym_tokens(str(before.get("summary", ""))) != number_and_acronym_tokens(
        str(after.get("summary", ""))
    ):
        return False
    if before.get("summary_cites", []) != after.get("summary_cites", []):
        return False

    for old_section, new_section in zip(before_sections, after_sections, strict=True):
        if not isinstance(old_section, Mapping) or not isinstance(new_section, Mapping):
            return False
        if old_section.get("type") != new_section.get("type"):
            return False
        if old_section.get("heading") != new_section.get("heading"):
            return False
        if old_section.get("columns", []) != new_section.get("columns", []):
            return False
        if old_section.get("type") == "table":
            old_rows, new_rows = old_section.get("rows", []), new_section.get("rows", [])
            if not isinstance(old_rows, list) or not isinstance(new_rows, list) or len(old_rows) != len(new_rows):
                return False
            for old_row, new_row in zip(old_rows, new_rows, strict=True):
                if not isinstance(old_row, Mapping) or not isinstance(new_row, Mapping):
                    return False
                if old_row.get("cites", []) != new_row.get("cites", []):
                    return False
                old_cells, new_cells = old_row.get("cells", []), new_row.get("cells", [])
                if (
                    not isinstance(old_cells, list)
                    or not isinstance(new_cells, list)
                    or len(old_cells) != len(new_cells)
                    or not all(isinstance(cell, str) and cell.strip() for cell in new_cells)
                ):
                    return False
                if any(number_and_acronym_tokens(str(a)) != number_and_acronym_tokens(str(b)) for a, b in zip(old_cells, new_cells, strict=True)):
                    return False
        else:
            old_items, new_items = old_section.get("items", []), new_section.get("items", [])
            if not isinstance(old_items, list) or not isinstance(new_items, list) or len(old_items) != len(new_items):
                return False
            for old_item, new_item in zip(old_items, new_items, strict=True):
                if not isinstance(old_item, Mapping) or not isinstance(new_item, Mapping):
                    return False
                if old_item.get("cites", []) != new_item.get("cites", []):
                    return False
                if not isinstance(new_item.get("text"), str) or not new_item["text"].strip():
                    return False
                if number_and_acronym_tokens(str(old_item.get("text", ""))) != number_and_acronym_tokens(
                    str(new_item.get("text", ""))
                ):
                    return False
    return True


def section_claims(sections: Sequence[Mapping[str, Any]]) -> list[dict[str, Any]]:
    """Flatten answer items and table rows for deterministic and LLM checks."""
    claims: list[dict[str, Any]] = []
    for section_index, section in enumerate(sections):
        if section.get("type") == "table":
            for row_index, row in enumerate(section.get("rows", [])):
                cells = row.get("cells", [])
                claims.append(
                    {
                        "id": len(claims) + 1,
                        "section_index": section_index,
                        "item_index": row_index,
                        "kind": "row",
                        "claim": " | ".join(str(cell) for cell in cells),
                        "cites": row.get("cites", []),
                    }
                )
        else:
            for item_index, item in enumerate(section.get("items", [])):
                claims.append(
                    {
                        "id": len(claims) + 1,
                        "section_index": section_index,
                        "item_index": item_index,
                        "kind": "item",
                        "claim": str(item.get("text", "")),
                        "cites": item.get("cites", []),
                    }
                )
    return claims


def contains_filler(value: str) -> bool:
    return bool(re.search(r"\b(?:as an ai|i think|in my opinion|according to (?:the )?model)\b", value, re.I))

