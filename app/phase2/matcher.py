"""Deterministic job title recognition, skill matching, and ranking."""

from __future__ import annotations

import re
from collections.abc import Mapping, Sequence
from typing import Any

from app.phase2.roles import fit_role, load_role_templates, load_skill_synonyms, skill_score

NOISE_TERMS = ("senior", "lead", "manager", "principal", "architect", "director", "head of")


def _contains_phrase(text: str, phrase: str) -> bool:
    pattern = rf"(?<!\w){re.escape(phrase.lower())}(?!\w)"
    return re.search(pattern, text.lower()) is not None


def recognize_role(title: str, roles: Sequence[Mapping[str, Any]]) -> Mapping[str, Any] | None:
    """Choose the configured role with most title-keyword hits; drop senior noise."""
    title_lower = title.lower()
    if any(_contains_phrase(title_lower, term) for term in NOISE_TERMS):
        return None

    best_role: Mapping[str, Any] | None = None
    best_hits = 0
    for role in roles:
        hits = sum(
            1 for keyword in role.get("title_keywords", [])
            if _contains_phrase(title_lower, str(keyword))
        )
        if hits > best_hits:
            best_role, best_hits = role, hits
    if best_role is not None:
        return best_role
    if re.search(r"\b(engineer|developer)\b", title_lower):
        return next((role for role in roles if role["role"] == "Software Engineer"), None)
    return None


def score_job(
    job: Mapping[str, Any],
    scores: Mapping[str, Any],
    *,
    target: float | None = None,
    roles: Sequence[Mapping[str, Any]] | None = None,
    synonyms: Mapping[str, Sequence[str]] | None = None,
) -> dict[str, Any] | None:
    """Score one job and return strengths, gaps, and its role grouping."""
    if roles is None or target is None:
        configured_target, configured_roles = load_role_templates()
        target = configured_target if target is None else target
        roles = configured_roles if roles is None else roles
    if synonyms is None:
        synonyms = load_skill_synonyms()

    title = str(job.get("title") or "")
    role = recognize_role(title, roles)
    if role is None:
        return None

    adjusted = {skill: float(weight) for skill, weight in role["weights"].items()}
    searchable = f"{title} {job.get('snippet') or ''}"
    hits: list[str] = []
    for skill, terms in synonyms.items():
        if any(_contains_phrase(searchable, str(term)) for term in terms):
            adjusted[skill] = adjusted.get(skill, 0.0) + 0.10
            hits.append(skill)
    total_weight = sum(adjusted.values())
    normalized = {skill: weight / total_weight for skill, weight in adjusted.items()}

    fit, used = fit_role(scores, normalized, target)
    if fit is None:
        return None
    matched: list[str] = []
    missing: list[str] = []
    for skill, weight in normalized.items():
        score = skill_score(scores.get(skill))
        if weight < 0.10 or score is None:
            continue
        if score >= target:
            matched.append(skill)
        elif score / target < 0.75:
            missing.append(skill)

    group = "Top matches" if fit >= 60 else "Stretch roles" if fit >= 40 else "Hidden"
    return {
        **job,
        "role_guess": role["role"],
        "fit": fit,
        "skills_used": used,
        "matched_skills": sorted(matched),
        "missing_skills": sorted(missing),
        "skill_hits": sorted(hits),
        "group": group,
    }


def rank_jobs(
    jobs: Sequence[Mapping[str, Any]],
    scores: Mapping[str, Any],
) -> list[dict[str, Any]]:
    """Score jobs and sort by fit then posted date, dropping low-fit/noise rows."""
    target, roles = load_role_templates()
    synonyms = load_skill_synonyms()
    ranked = [
        result
        for job in jobs
        if (result := score_job(job, scores, target=target, roles=roles, synonyms=synonyms))
        and result["fit"] >= 40
    ]
    ranked.sort(
        key=lambda job: (job["fit"], str(job.get("posted_at") or "")),
        reverse=True,
    )
    return ranked
