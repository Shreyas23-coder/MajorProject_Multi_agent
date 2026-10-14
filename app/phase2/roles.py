"""Role templates and profile-fit calculations."""

from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path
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
