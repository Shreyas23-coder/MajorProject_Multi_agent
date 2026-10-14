"""Deterministic job-description skill extraction and fit analysis."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

from app.phase2.roles import fit_role, load_role_templates, load_skill_synonyms, skill_score

ROADMAPS = {
    "DSA": "Practice arrays, strings, trees, and time-complexity questions.",
    "DBMS": "Review SQL joins, normalization, indexes, and transactions.",
    "OS": "Study processes, threads, memory, scheduling, and Linux basics.",
    "Networks": "Review HTTP, DNS, TCP/IP, TLS, and load-balancing basics.",
    "Aptitude": "Practice timed quantitative, verbal, and logical-reasoning questions.",
    "JavaScript": "Practice ES6, asynchronous JavaScript, and browser fundamentals.",
    "React": "Build a small React app using components, state, and data fetching.",
    "Backend": "Build and document a REST API with authentication and validation.",
    "Cloud": "Deploy a small service and practice cloud networking and monitoring.",
    "AI": "Build a small ML or LLM project and document evaluation and limitations.",
    "Coding": "Solve timed Python problems and explain the complexity of each solution.",
}


def detect_skills(text: str) -> list[str]:
    """Find skills whose configured whole-word synonyms appear in the text."""
    import re

    lowered = text.lower()
    synonyms = load_skill_synonyms()
    return sorted(
        skill
        for skill, terms in synonyms.items()
        if any(
            re.search(rf"(?<!\w){re.escape(term.lower())}(?!\w)", lowered)
            for term in terms
        )
    )


def choose_role(
    text: str,
    roles: Sequence[Mapping[str, Any]],
    preferred_role: str | None = None,
) -> Mapping[str, Any] | None:
    if preferred_role:
        return next((role for role in roles if role["role"] == preferred_role), None)

    from app.phase2.matcher import _contains_phrase

    best = None
    best_hits = 0
    for role in roles:
        hits = sum(
            1 for keyword in role.get("title_keywords", [])
            if _contains_phrase(text, str(keyword))
        )
        if hits > best_hits:
            best, best_hits = role, hits
    return best


def analyze_job_description(
    description: str,
    scores: Mapping[str, Any],
    *,
    title: str = "",
    preferred_role: str | None = None,
) -> dict[str, Any]:
    """Compute role fit, strengths, gaps, and a fixed-code learning roadmap."""
    target, roles = load_role_templates()
    combined = f"{title}\n{description}"
    required_skills = detect_skills(combined)
    role = choose_role(combined, roles, preferred_role)
    if role is not None:
        weights = {str(skill): float(weight) for skill, weight in role["weights"].items()}
        role_name = str(role["role"])
    elif required_skills:
        weights = {skill: 1 / len(required_skills) for skill in required_skills}
        role_name = "Skills-based match"
    else:
        return {
            "role": None,
            "fit": None,
            "skills_used": 0,
            "required_skills": [],
            "strengths": [],
            "gaps": [],
            "roadmap": [],
            "message": "I could not identify the project's tracked skills in this description.",
        }

    fit, used = fit_role(scores, weights, target)
    strengths: list[str] = []
    gaps: list[str] = []
    for skill, weight in weights.items():
        if weight < 0.10:
            continue
        score = skill_score(scores.get(skill))
        if score is None:
            continue
        if score >= target:
            strengths.append(skill)
        elif score / target < 0.75:
            gaps.append(skill)

    return {
        "role": role_name,
        "fit": fit,
        "skills_used": used,
        "skills_total": len(weights),
        "required_skills": required_skills,
        "strengths": sorted(strengths),
        "gaps": sorted(gaps),
        "roadmap": [ROADMAPS[skill] for skill in sorted(gaps)],
        "message": "Match percentage is calculated from assessment scores and role weights.",
    }
