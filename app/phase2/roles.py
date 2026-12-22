"""Role templates and profile-fit calculations."""

from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path
import re
from typing import Any

import yaml

from app.config import PROJECT_ROOT

CONFIG_DIR = PROJECT_ROOT / "Data" / "Config"
ROLE_TEMPLATES_PATH = CONFIG_DIR / "role_templates.yaml"
SKILL_SYNONYMS_PATH = CONFIG_DIR / "skill_synonyms.yaml"


def load_role_templates() -> tuple[float, list[dict[str, Any]]]:
    """Load and validate role weights and search metadata."""
    raw = yaml.safe_load(ROLE_TEMPLATES_PATH.read_text(encoding="utf-8")) or {}
    target = float(raw.get("target_score", 60))
    roles = raw.get("roles")
    if not isinstance(roles, list) or not roles:
        raise ValueError("Role templates must contain a non-empty roles list.")

    names: set[str] = set()
    for role in roles:
        if not isinstance(role, dict) or not role.get("role"):
            raise ValueError("Every role template needs a role name.")
        name = str(role["role"])
        if name in names:
            raise ValueError(f"Duplicate role template: {name}")
        names.add(name)
        weights = role.get("weights")
        if not isinstance(weights, dict) or not weights:
            raise ValueError(f"Role {name!r} must define skill weights.")
        if any(float(weight) < 0 for weight in weights.values()):
            raise ValueError(f"Role {name!r} has a negative skill weight.")
        if abs(sum(float(weight) for weight in weights.values()) - 1.0) > 0.001:
            raise ValueError(f"Role {name!r} weights must sum to 1.00.")

    return target, roles


def load_skill_synonyms() -> dict[str, list[str]]:
    """Load job-description vocabulary mapped to project skills."""
    raw = yaml.safe_load(SKILL_SYNONYMS_PATH.read_text(encoding="utf-8")) or {}
    if not isinstance(raw, dict):
        raise ValueError("Skill synonyms must be a YAML mapping.")
    return {
        str(skill): [str(term) for term in terms]
        for skill, terms in raw.items()
        if isinstance(terms, list)
    }


_NEGATIVE_REQUIREMENT = re.compile(
    r"\b(?:not\s+for\s+you\s+if|should\s+not\s+apply|who\s+this\s+is\s+not\s+for|"
    r"we\s+do\s+not\s+want|what\s+we\s+do\s+not|what\s+we\s+don['’]t)\b",
    re.IGNORECASE,
)
_NICE_REQUIREMENT = re.compile(
    r"\b(?:nice[\s-]+to[\s-]+have|preferred|bonus|good[\s-]+to[\s-]+have|plus)\b",
    re.IGNORECASE,
)
_MUST_REQUIREMENT = re.compile(
    r"\b(?:requirements?|must[\s-]+have|required|mandatory|what\s+you\s+need|qualifications?)\b",
    re.IGNORECASE,
)
_SECTION_TRIGGER = re.compile(
    rf"{_NEGATIVE_REQUIREMENT.pattern}|{_NICE_REQUIREMENT.pattern}|{_MUST_REQUIREMENT.pattern}",
    re.IGNORECASE,
)
_KNOWN_SECTION_HEADINGS = re.compile(
    r"^(?:responsibilities|role summary|about the role|about us|what you(?:'|’)ll do|"
    r"what you(?:'|’)ll bring|who we are|candidate profile|experience|experience required|"
    r"essential skills|desirable skills|technical skills|how to apply|what we offer|"
    r"must[\s-]+have(?:\s+skills?)?|nice[\s-]+to[\s-]+have(?:\s+skills?)?|"
    r"requirements?|required skills?|mandatory|qualifications?|preferred skills?|"
    r"bonus|good[\s-]+to[\s-]+have|this role.*not for you if|who this is not for)\b",
    re.IGNORECASE,
)


def _section_heading(line: str) -> tuple[bool, str | None, str]:
    """Return whether a line starts a section, its class, and any inline body."""
    markdown_heading = bool(re.match(r"^\s{0,3}#{1,6}\s+", line))
    cleaned = re.sub(r"^\s{0,3}#{1,6}\s*", "", line).strip()
    if not cleaned or re.match(r"^\s*(?:[-*•]|\d+[.)])\s+", cleaned):
        return False, None, cleaned
    if _NEGATIVE_REQUIREMENT.search(cleaned):
        _, separator, body = cleaned.partition(":")
        return True, "negative", body.strip() if separator else ""
    label, separator, body = cleaned.partition(":")
    normalized = re.sub(r"^[A-Da-d][.)]\s*", "", label).strip()
    known = bool(_KNOWN_SECTION_HEADINGS.match(normalized))
    trigger_heading = bool(
        _NICE_REQUIREMENT.fullmatch(normalized)
        or _MUST_REQUIREMENT.fullmatch(normalized)
    )
    prose_leadin = re.match(
        r"^(?:for example|for instance|e\.g\.?|i\.e\.?|including|such as|note)\b",
        normalized,
        re.IGNORECASE,
    )
    generic_heading = bool(
        separator
        and len(normalized) <= 64
        and len(normalized.split()) <= 8
        and not re.search(r"[.!?]", normalized)
        and not prose_leadin
    )
    is_heading = markdown_heading or known or trigger_heading or generic_heading
    if not is_heading:
        return False, None, cleaned
    kind = "nice" if _NICE_REQUIREMENT.search(normalized) else "must"
    return True, kind, body.strip() if separator else ""


def parse_requirement_sections(title: str, description: str) -> list[dict[str, str]]:
    """Split a job description into allowed must-have and nice-to-have text.

    Unlabeled text is treated as must-have. A negative section is skipped until
    the next recognizable heading. Inline section triggers switch classification
    for the text that follows them.
    """
    sections: list[dict[str, str]] = []
    current_kind = "must"
    ignoring = False

    def append(text: str, kind: str) -> None:
        value = re.sub(r"\s+", " ", text).strip()
        if value and kind in {"must", "nice"}:
            sections.append({"kind": kind, "text": value})

    def consume_inline(text: str, kind: str, ignoring: bool) -> tuple[str, bool]:
        cursor = 0
        for match in _SECTION_TRIGGER.finditer(text):
            if not ignoring:
                append(text[cursor:match.start()], kind)
            trigger = match.group(0)
            if _NEGATIVE_REQUIREMENT.fullmatch(trigger):
                kind, ignoring = "negative", True
            elif _NICE_REQUIREMENT.fullmatch(trigger):
                kind, ignoring = "nice", False
            else:
                kind, ignoring = "must", False
            cursor = match.end()
        if not ignoring:
            append(text[cursor:], kind)
        return kind, ignoring

    source = "\n".join(part for part in (title, description) if part)
    for line in source.splitlines():
        stripped = line.strip()
        if not stripped:
            continue
        is_heading, heading_kind, body = _section_heading(line)
        if is_heading:
            current_kind = heading_kind or "must"
            ignoring = current_kind == "negative"
            if not ignoring and body:
                current_kind, ignoring = consume_inline(body, current_kind, ignoring)
            continue
        current_kind, ignoring = consume_inline(line, current_kind, ignoring)
    return sections


def inspect_job_requirements(
    title: str,
    description: str,
    synonyms: Mapping[str, list[str]] | None = None,
) -> dict[str, Any]:
    """Return recognized requirement skills, classes, and short source evidence."""
    synonym_map = synonyms if synonyms is not None else load_skill_synonyms()
    sections = parse_requirement_sections(title, description)
    classified: dict[str, set[str]] = {}
    evidence: dict[str, list[str]] = {}

    for section in sections:
        text = section["text"]
        kind = section["kind"]
        for skill, terms in synonym_map.items():
            for term in terms:
                pattern = re.compile(rf"(?<!\w){re.escape(str(term))}(?!\w)", re.IGNORECASE)
                for match in pattern.finditer(text):
                    classified.setdefault(str(skill), set()).add(kind)
                    items = evidence.setdefault(str(skill), [])
                    if len(items) >= 2:
                        continue
                    start = max(0, match.start() - 40)
                    end = min(len(text), start + 100)
                    snippet = re.sub(r"\s+", " ", text[start:end]).strip()
                    if len(snippet) > 100:
                        snippet = snippet[:100].rsplit(" ", 1)[0]
                    if snippet and snippet not in items:
                        items.append(snippet)

    skill_classes = {
        skill: ("must_have" if "must" in kinds else "nice_to_have")
        for skill, kinds in classified.items()
    }
    must_have = sorted(skill for skill, kind in skill_classes.items() if kind == "must_have")
    nice_to_have = sorted(skill for skill, kind in skill_classes.items() if kind == "nice_to_have")
    return {
        "sections": sections,
        "allowed_text": "\n".join(section["text"] for section in sections),
        "skill_classes": skill_classes,
        "must_have": must_have,
        "nice_to_have": nice_to_have,
        "required_skills": sorted(skill_classes),
        "evidence": evidence,
    }


def skill_score(value: Any) -> float | None:
    """Accept either a raw number or the profile's {score: ...} shape."""
    if isinstance(value, Mapping):
        value = value.get("score")
    return None if value is None else float(value)


def fit_role(
    scores: Mapping[str, Any],
    weights: Mapping[str, float],
    target: float = 60,
) -> tuple[int | None, int]:
    """Calculate weighted fit, rescaling weights for skills with available data."""
    numerator = denominator = 0.0
    used = 0
    for skill, raw_weight in weights.items():
        weight = float(raw_weight)
        score = skill_score(scores.get(skill))
        if score is None or weight <= 0:
            continue
        numerator += weight * min(max(score, 0.0) / target, 1.0)
        denominator += weight
        used += 1
    if denominator == 0:
        return None, 0
    return round(100 * numerator / denominator), used


def rank_roles(scores: Mapping[str, Any]) -> list[dict[str, Any]]:
    """Return role templates in descending profile-fit order."""
    target, roles = load_role_templates()
    ranked = []
    for position, role in enumerate(roles):
        fit, used = fit_role(scores, role["weights"], target)
        ranked.append(
            {
                **role,
                "fit": fit,
                "skills_used": used,
                "skills_total": len(role["weights"]),
                "eligible": used >= 4,
                "_position": position,
            }
        )
    ranked.sort(key=lambda item: (item["fit"] is not None, item["fit"] or -1, -item["_position"]), reverse=True)
    for role in ranked:
        role.pop("_position", None)
    return ranked
