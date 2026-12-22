"""Deterministic job-description analysis with a bounded local explanation."""

from __future__ import annotations

import json
import logging
import re
from collections.abc import Mapping, Sequence
from typing import Any

from app import llm
from app.phase2.matcher import NOISE_TERMS
from app.phase2.matcher import job_skill_weights, score_job
from app.phase2.roles import (
    inspect_job_requirements,
    load_role_templates,
    load_skill_synonyms,
    skill_score,
)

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

logger = logging.getLogger(__name__)


def detect_skills(text: str) -> list[str]:
    """Find whole-word configured skill synonyms, excluding negative sections."""
    return inspect_job_requirements("", text)["required_skills"]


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


def _experience_phrase(text: str) -> str | None:
    range_pattern = re.compile(
        r"\b(?P<minimum>\d{1,2})\s*(?:-|–|to)\s*\d{1,2}\s*(?:years?|yrs?)\b",
        re.IGNORECASE,
    )
    occupied: list[tuple[int, int]] = []
    for match in range_pattern.finditer(text):
        occupied.append(match.span())
        if int(match.group("minimum")) >= 3:
            return re.sub(r"\s+", " ", match.group(0)).strip()

    patterns = (
        re.compile(r"\b(?:minimum|min\.?|at\s+least|more\s+than|over)\s*\d{1,2}\s*(?:years?|yrs?)\b", re.I),
        re.compile(r"\b\d{1,2}\s*\+\s*(?:years?|yrs?)\b", re.I),
        re.compile(r"\b\d{1,2}\s*(?:years?|yrs?)\b", re.I),
    )
    for pattern in patterns:
        for match in pattern.finditer(text):
            if any(start <= match.start() < end for start, end in occupied):
                continue
            number_match = re.search(r"\d{1,2}", match.group(0))
            if number_match and int(number_match.group(0)) >= 3:
                return re.sub(r"\s+", " ", match.group(0)).strip()
    return None


def _level_warning(title: str, allowed_text: str) -> str | None:
    years = _experience_phrase(f"{title}\n{allowed_text}")
    if years:
        return f"This role asks for {years}; it is not entry-level."
    lowered_title = title.casefold()
    if any(re.search(rf"(?<!\w){re.escape(term)}(?!\w)", lowered_title) for term in NOISE_TERMS):
        return "This role has a senior-level title; it may not be entry-level."
    return None


def _classify_skills(
    skills: Sequence[str], scores: Mapping[str, Any]
) -> tuple[list[str], list[str], list[str], dict[str, float | None]]:
    strengths: list[str] = []
    partial: list[str] = []
    gaps: list[str] = []
    skill_scores: dict[str, float | None] = {}
    for skill in skills:
        score = skill_score(scores.get(skill))
        skill_scores[skill] = score
        if score is None or score < 40:
            gaps.append(skill)
        elif score < 70:
            partial.append(skill)
        else:
            strengths.append(skill)
    return sorted(strengths), sorted(partial), sorted(gaps), skill_scores


def _normalize_weights(weights: Mapping[str, float]) -> dict[str, float]:
    total = sum(max(float(weight), 0.0) for weight in weights.values())
    if total <= 0:
        return {}
    return {skill: max(float(weight), 0.0) / total for skill, weight in weights.items()}


def analyze_job_description(
    description: str,
    scores: Mapping[str, Any],
    *,
    title: str = "",
    preferred_role: str | None = None,
) -> dict[str, Any]:
    """Compute all numeric and skill-classification facts without using an LLM."""
    target, roles = load_role_templates()
    synonyms = load_skill_synonyms()
    requirements = inspect_job_requirements(title, description, synonyms)
    required_skills = requirements["required_skills"]
    role = choose_role(title, roles, preferred_role) or choose_role(requirements["allowed_text"], roles)
    role_name = str(role["role"]) if role else ("General match" if required_skills else None)
    level_warning = _level_warning(title, requirements["allowed_text"])

    if role is not None:
        job = {"title": title, "description": description}
        normalized_weights, _hits, _parsed = job_skill_weights(job, role, synonyms)
        score_result = score_job(
            job,
            scores,
            target=target,
            roles=roles,
            synonyms=synonyms,
            role_override=role,
            include_scoring_weights=True,
        )
        skill_weights = (
            score_result.get("_scoring_weights", normalized_weights)
            if score_result is not None
            else normalized_weights
        )
        skills_used = int(score_result["skills_used"]) if score_result is not None else sum(
            skill_score(scores.get(skill)) is not None for skill in role["weights"]
        )
        skills_total = len(role["weights"])
        computed_fit = score_result["fit"] if score_result is not None else None
    elif required_skills:
        factors = {
            skill: (0.5 if requirements["skill_classes"].get(skill) == "nice_to_have" else 2.0)
            for skill in required_skills
        }
        skill_weights = _normalize_weights(factors)
        general_role = {
            "role": "General match",
            "title_keywords": ["__vtu_general_match__"],
            "weights": skill_weights,
        }
        score_result = score_job(
            {"title": "__vtu_general_match__", "description": description},
            scores,
            target=target,
            roles=[general_role],
            synonyms={},
            role_override=general_role,
            apply_requirement_weights=False,
        )
        skills_used = int(score_result["skills_used"]) if score_result is not None else sum(
            skill_score(scores.get(skill)) is not None for skill in required_skills
        )
        skills_total = len(required_skills)
        computed_fit = score_result["fit"] if score_result is not None else None
    else:
        skill_weights = {}
        skills_used = 0
        skills_total = 0
        computed_fit = None

    tracked_profile_skills = sum(
        skill_score(scores.get(skill)) is not None for skill in synonyms
    )
    fit = computed_fit if tracked_profile_skills >= 4 and required_skills else None
    strengths, partial, gaps, skill_scores = _classify_skills(required_skills, scores)
    verdict = "strong" if fit is not None and fit >= 70 else (
        "fair" if fit is not None and fit >= 40 else "weak" if fit is not None else None
    )
    roadmap_skills = (gaps + partial)[:3]

    if not required_skills:
        message = "I could not identify the project's tracked skills in this description."
    elif tracked_profile_skills < 4:
        message = "Take more exams for a personal fit."
    elif fit is None:
        message = "Your profile has no scored skills relevant to this match."
    else:
        message = "Fit and skill classifications are calculated from your assessment scores and the job requirements."

    return {
        "role": role_name,
        "fit": fit,
        "skills_used": skills_used,
        "skills_total": skills_total,
        "required_skills": required_skills,
        "strengths": strengths,
        "gaps": gaps,
        "roadmap": [ROADMAPS[skill] for skill in roadmap_skills if skill in ROADMAPS],
        "message": message,
        "verdict": verdict,
        "partial": partial,
        "must_have": requirements["must_have"],
        "nice_to_have": requirements["nice_to_have"],
        "evidence": requirements["evidence"],
        "level_warning": level_warning,
        "analysis_mode": "code_only",
        "ai_notice": None,
        "skill_scores": skill_scores,
        "skill_weights": skill_weights,
        "summary": None,
        "why": [],
        "advice": None,
        "ai_roadmap": [],
    }


def _fact_sheet(result: Mapping[str, Any]) -> dict[str, Any]:
    allowed_skills = result["required_skills"]
    scores = result["skill_scores"]
    return {
        "role": result["role"],
        "fit": result["fit"],
        "verdict": result["verdict"],
        "level_warning": result["level_warning"],
        "skills": [
            {
                "skill": skill,
                "score": scores.get(skill),
                "class": "strength" if skill in result["strengths"] else (
                    "partial" if skill in result["partial"] else "gap"
                ),
                "requirement": "nice_to_have" if skill in result["nice_to_have"] else "must_have",
            }
            for skill in allowed_skills
        ],
        "gap_skills": [
            {"skill": skill, "weight": result["skill_weights"].get(skill, 0.0)}
            for skill in result["gaps"]
        ],
        "evidence": result["evidence"],
    }


def _word_count(value: str) -> int:
    return len(value.split())


def _limit_words(value: str, limit: int) -> str:
    return " ".join(value.strip().split()[:limit])


def _validate_explanation(
    value: Any,
    result: Mapping[str, Any],
    synonyms: Mapping[str, Sequence[str]],
) -> dict[str, Any]:
    required_fields = {"summary", "why", "advice", "roadmap"}
    if not isinstance(value, dict) or not required_fields <= set(value):
        raise ValueError("invalid JSON shape")
    raw_summary = value.get("summary") if isinstance(value.get("summary"), str) else ""
    raw_why = value.get("why")
    why_items = raw_why if isinstance(raw_why, list) else ([raw_why] if isinstance(raw_why, str) else [])
    raw_advice = value.get("advice") if isinstance(value.get("advice"), str) else ""
    raw_roadmap = value.get("roadmap")
    roadmap_items = raw_roadmap if isinstance(raw_roadmap, list) else []
    permitted_roadmap_skills = set(result["gaps"]) | set(result["partial"])
    allowed_skills = set(result["required_skills"])
    role_name = str(result.get("role") or "")
    allowed_numbers = set()
    if result.get("fit") is not None:
        allowed_numbers.add(float(result["fit"]))
    allowed_numbers.update(float(score) for score in result["skill_scores"].values() if score is not None)
    numeric_pattern = re.compile(r"(?<!\w)(\d+(?:\.\d+)?)\s*(%)?")
    number_words = re.compile(
        r"\b(?:zero|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|hundred|thousand)\b",
        re.IGNORECASE,
    )

    def is_safe(text: str) -> bool:
        for match in numeric_pattern.finditer(text):
            if float(match.group(1)) not in allowed_numbers:
                return False
        if number_words.search(text):
            return False
        for skill, terms in synonyms.items():
            if skill in allowed_skills:
                continue
            if re.search(rf"(?<!\w){re.escape(skill)}(?!\w)", role_name, re.I):
                continue
            if any(re.search(rf"(?<!\w){re.escape(str(term))}(?!\w)", text, re.I) for term in [skill, *terms]):
                return False
        return True

    summary = _limit_words(raw_summary, 60)
    if summary and not is_safe(summary):
        summary = ""
    why = [
        text
        for item in why_items
        if isinstance(item, str)
        for text in [_limit_words(item, 24)]
        if text and is_safe(text)
    ][:3]
    advice = _limit_words(raw_advice, 40)
    if advice and not is_safe(advice):
        advice = ""

    roadmap = []
    for item in roadmap_items[:3]:
        if not isinstance(item, dict):
            continue
        skill_name = item.get("skill")
        if not isinstance(skill_name, str) or skill_name not in permitted_roadmap_skills:
            continue
        raw_steps = item.get("steps")
        if not isinstance(raw_steps, list):
            continue
        steps = [
            text
            for step in raw_steps
            if isinstance(step, str)
            for text in [_limit_words(step, 20)]
            if text and is_safe(text)
        ][:3]
        if steps:
            roadmap.append({"skill": skill_name, "steps": steps})

    if not (summary or why or advice or roadmap):
        raise ValueError("no safe explanation content")

    return {"summary": summary, "why": why, "advice": advice, "roadmap": roadmap}



def _profile_guidance(result: Mapping[str, Any]) -> tuple[str, list[str], str]:
    role = str(result.get("role") or "this role")
    scores = result["skill_scores"]

    def labels(skills: Sequence[str]) -> str:
        values = []
        for skill in skills:
            score = scores.get(skill)
            values.append(f"{skill} ({score:g})" if score is not None else f"{skill} (not assessed)")
        return ", ".join(values)

    fit = result.get("fit")
    if fit is None:
        summary = f"A personal fit for {role} is not available yet from your assessed profile."
    else:
        summary = (
            f"Your code-calculated fit for {role} is {fit:g}%, using "
            f"{result['skills_used']} of {result['skills_total']} weighted role skills."
        )

    why = []
    for heading, key in (
        ("Strengths", "strengths"),
        ("Partial requirements", "partial"),
        ("Gaps", "gaps"),
    ):
        skills = result.get(key, [])
        if skills:
            why.append(f"{heading}: {labels(skills)}.")
    nice_to_have = result.get("nice_to_have", [])
    if nice_to_have:
        why.append(f"Nice-to-have requirements: {labels(nice_to_have)}.")

    priority = list(dict.fromkeys([*result.get("gaps", []), *result.get("partial", [])]))
    if priority:
        advice = f"Prioritize {labels(priority)} and use the learning roadmap to practice these job requirements."
    elif nice_to_have:
        advice = f"Your tracked must-have skills are strong; review the optional requirements: {labels(nice_to_have)}."
    else:
        advice = "Your tracked requirements are strong; use project examples to support your application."
    return summary, why, advice


def explain_job_description(
    description: str,
    scores: Mapping[str, Any],
    *,
    title: str = "",
) -> dict[str, Any]:
    """Recompute code-owned facts and attach a validated Qwen explanation."""
    result = analyze_job_description(description, scores, title=title)
    if not result["required_skills"]:
        result["ai_notice"] = "AI explanation unavailable: no tracked requirements were recognized."
        return result

    facts = _fact_sheet(result)
    messages = [
        {
            "role": "system",
            "content": (
                "Explain only the supplied computed facts. Return one JSON object containing these keys: "
                "summary (at most 60 words), why (at most 3 short strings), advice (at most 40 words), "
                "roadmap (at most 3 objects with skill and 1 to 3 short steps). Use only skill names "
                "in the factsheet; roadmap skills must be gaps or partial skills. Do not introduce numbers "
                "or percentages, including number words; the application computes all numbers and labels. "
                "Explain strengths and partial or gap skills as improvement areas. In advice, distinguish "
                "nice-to-have requirements from must-have requirements by name; if no nice-to-have skills "
                "are listed, say that none were identified. Do not present a nice-to-have as required, and "
                "do not mention any skill outside the factsheet."
            ),
        },
        {"role": "user", "content": json.dumps(facts, ensure_ascii=False, separators=(",", ":"))},
    ]

    validation_issue: str | None = None
    try:
        for attempt in range(2):
            request_messages = messages
            if validation_issue:
                request_messages = [
                    {
                        "role": "system",
                        "content": (
                            messages[0]["content"]
                            + " Your previous answer failed validation: "
                            + validation_issue
                            + ". Correct that issue and return the required JSON only."
                        ),
                    },
                    messages[1],
                ]
            raw = llm.chat(
                request_messages,
                temperature=0.2,
                json_mode=True,
                think=False,
                timeout=60,
                keep_alive="10m",
            )
            if isinstance(raw, dict) and "error" in raw:
                raise ValueError("invalid JSON")
            try:
                explanation = _validate_explanation(raw, result, load_skill_synonyms())
                break
            except ValueError as exc:
                if attempt == 0:
                    validation_issue = str(exc)
                    continue
                raise
    except Exception as exc:
        reason = getattr(exc, "reason", None)
        if reason == "timeout" or "timeout" in type(exc).__name__.casefold():
            short_reason = "request timed out"
        elif isinstance(exc, ValueError) and "invalid JSON" in str(exc):
            short_reason = "model returned invalid JSON"
        elif isinstance(exc, ValueError):
            short_reason = "response failed validation"
        else:
            short_reason = "local model unavailable"
        detail = str(exc) if isinstance(exc, ValueError) else type(exc).__name__
        logger.warning("Paste-JD explanation unavailable: %s (%s)", short_reason, detail)
        result["analysis_mode"] = "code_only"
        result["ai_notice"] = f"AI explanation unavailable: {short_reason}."
        result["summary"], result["why"], result["advice"] = _profile_guidance(result)
        return result

    result["analysis_mode"] = "code_plus_ai"
    result["ai_notice"] = None
    result["summary"] = explanation["summary"]
    result["why"] = explanation["why"]
    result["advice"] = explanation["advice"]
    result["ai_roadmap"] = explanation["roadmap"]
    return result
