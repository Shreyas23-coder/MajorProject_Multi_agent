"""Paste-JD scoring and explanation tests; all state and model calls are local mocks."""

from __future__ import annotations

import json
import secrets
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app import llm
from app.main import app
from app.phase2 import jd, routes
from app.phase2.matcher import score_job
from app.phase2.roles import load_skill_synonyms


SAMPLE_PATH = Path(__file__).resolve().parents[1] / "Docs" / "jsearch_sample_response.json"


def _sample_jobs() -> list[dict[str, Any]]:
    envelope = json.loads(SAMPLE_PATH.read_text(encoding="utf-8"))
    return envelope["data"]["jobs"]


def _full_scores(value: float = 75) -> dict[str, float | None]:
    return {skill: value for skill in load_skill_synonyms()}


def _valid_explanation() -> dict[str, Any]:
    return {
        "summary": "The listed evidence maps to the role requirements.",
        "why": ["The profile shows relevant Backend and DBMS experience."],
        "advice": "Practice explaining the projects behind these skills.",
        "roadmap": [],
    }


@pytest.fixture
def real_jd_fixtures() -> list[dict[str, Any]]:
    jobs = _sample_jobs()
    assert len(jobs) == 10
    return jobs


@pytest.mark.parametrize("job_index", range(10))
def test_real_jsearch_jobs_are_supported_as_jd_fixtures(real_jd_fixtures, job_index):
    job = real_jd_fixtures[job_index]
    result = jd.analyze_job_description(
        str(job.get("job_description") or ""),
        _full_scores(),
        title=str(job.get("job_title") or ""),
    )

    assert result["analysis_mode"] == "code_only"
    assert {"role", "fit", "required_skills", "must_have", "nice_to_have", "evidence"} <= result.keys()
    for snippets in result["evidence"].values():
        assert len(snippets) <= 2
        assert all(len(snippet) <= 100 for snippet in snippets)


def test_negative_ai_agent_section_is_not_counted_as_skills():
    description = """Requirements:
Build LLM-driven autonomous agents with Python.

Nice to have:
Docker.

This Role Is Probably Not For You If...
You avoid algorithms, problem solving, Linux, operating systems, React, SQL, and TCP/IP.
"""
    result = jd.analyze_job_description(description, _full_scores(), title="Junior AI Engineer")

    assert result["role"] == "ML / AI Engineer"
    assert {"AI", "Coding", "Cloud"} <= set(result["required_skills"])
    assert not ({"DSA", "OS", "React", "DBMS", "Networks"} & set(result["required_skills"]))
    assert result["nice_to_have"] == ["Cloud"]


def test_agentic_ai_requirements_map_into_existing_role_skills(monkeypatch):
    description = """Agentic AI Engineer
Requirements:
Plan autonomous agents with planning and search algorithms, multi-agent systems,
distributed systems, state machines, knowledge representation, optimization,
decision theory, reasoning under uncertainty, asynchronous systems, AI evaluation,
LangGraph, and enterprise memory architecture.
Nice to have:
Kubernetes and reliable execution in production.
"""
    monkeypatch.setattr(jd.llm, "chat", lambda *_args, **_kwargs: _valid_explanation())

    result = jd.explain_job_description(description, _full_scores(), title="Agentic AI Engineer")

    assert result["role"] == "ML / AI Engineer"
    assert {"AI", "DSA", "DBMS", "OS", "Networks", "Backend", "Cloud"} <= set(result["required_skills"])
    assert result["nice_to_have"] == ["Cloud"]
    assert result["analysis_mode"] == "code_plus_ai"


def test_must_have_weights_exceed_nice_to_have_weights():
    result = jd.analyze_job_description(
        "Requirements:\nREST API, SQL, Python.\nNice to have:\nLinux, Docker.",
        _full_scores(),
        title="Junior Backend Developer",
    )

    assert {"Backend", "DBMS", "Coding"} <= set(result["must_have"])
    assert {"OS", "Cloud"} <= set(result["nice_to_have"])
    assert result["skill_weights"]["Backend"] > result["skill_weights"]["OS"]
    assert result["skill_weights"]["DBMS"] > result["skill_weights"]["Cloud"]


def test_qwen_explanation_distinguishes_nice_to_have_skills(monkeypatch):
    captured: list[dict[str, Any]] = []

    def fake_chat(messages, **_kwargs):
        captured.append(json.loads(messages[1]["content"]))
        return {
            "summary": "The profile shows a useful foundation for this frontend role.",
            "why": ["React is a required skill with relevant profile evidence."],
            "advice": "React is required; JavaScript is optional and can strengthen your application.",
            "roadmap": [],
        }

    monkeypatch.setattr(jd.llm, "chat", fake_chat)
    result = jd.explain_job_description(
        "Required skills: React.\nNice to have: TypeScript.",
        _full_scores(75),
        title="Frontend Developer",
    )

    skill_requirements = {
        item["skill"]: item["requirement"] for item in captured[0]["skills"]
    }
    assert skill_requirements["React"] == "must_have"
    assert skill_requirements["JavaScript"] == "nice_to_have"
    assert result["analysis_mode"] == "code_plus_ai"
    assert "JavaScript is optional" in result["advice"]


def test_paste_jd_fit_is_the_job_matcher_fit_for_the_same_job(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr("app.phase2.matcher.JOB_FIT_TARGET", 80.0)
    title = "Junior Backend Developer"
    description = "Requirements:\nREST API, SQL databases, backend services, and Python."
    scores = _full_scores(67)

    result = jd.analyze_job_description(description, scores, title=title)
    job_match = score_job({"title": title, "description": description}, scores)

    assert job_match is not None
    assert result["fit"] == job_match["fit"]


@pytest.mark.parametrize(
    ("score", "expected_fit", "expected_verdict"),
    [(56, 70, "strong"), (32, 40, "fair"), (31, 39, "weak")],
)
def test_verdict_thresholds_use_the_code_computed_fit(monkeypatch, score, expected_fit, expected_verdict):
    monkeypatch.setattr("app.phase2.matcher.JOB_FIT_TARGET", 80.0)
    scores = {skill: None for skill in load_skill_synonyms()}
    scores.update({"DBMS": 80, "DSA": 80, "React": 80, "Networks": 80, "Coding": score})

    result = jd.analyze_job_description("Python programming", scores, title="Unclassified role")

    assert result["fit"] == expected_fit
    assert result["verdict"] == expected_verdict


def test_detected_skills_are_always_classified_as_strength_partial_or_gap():
    scores = _full_scores(80)
    scores.update({"Coding": 20, "DBMS": 55})
    result = jd.analyze_job_description(
        "JavaScript, React, Python, and SQL are required.",
        scores,
        title="Frontend Developer",
    )

    assert result["strengths"]
    assert result["partial"]
    assert result["gaps"]
    assert set(result["required_skills"]) == set(result["strengths"] + result["partial"] + result["gaps"])


def test_three_or_more_years_and_senior_titles_create_level_warnings():
    result = jd.analyze_job_description(
        "Requirements:\nPython and REST API experience. Minimum 3 years required.",
        _full_scores(),
        title="Senior Backend Developer",
    )

    assert result["level_warning"] == "This role asks for Minimum 3 years; it is not entry-level."


def test_fewer_than_four_profile_skills_returns_no_personal_fit():
    scores = {skill: None for skill in load_skill_synonyms()}
    scores.update({"DBMS": 70, "Backend": 55, "Coding": None})
    result = jd.analyze_job_description(
        "REST API, SQL and Python are required.", scores, title="Backend Developer"
    )

    assert result["required_skills"]
    assert result["fit"] is None
    assert result["verdict"] is None
    assert result["message"] == "Take more exams for a personal fit."


def test_qwen_can_explain_detected_skills_without_inventing_a_fit(monkeypatch):
    captured: list[dict[str, Any]] = []

    def fake_chat(messages, **_kwargs):
        captured.append(json.loads(messages[1]["content"]))
        return {
            "summary": "The requirements are clear, but the profile has no scored skills yet.",
            "why": ["JavaScript and React remain unassessed."],
            "advice": "Complete assessments for these skills before relying on a personal fit estimate.",
            "roadmap": [],
        }

    monkeypatch.setattr(jd.llm, "chat", fake_chat)
    scores = {skill: None for skill in load_skill_synonyms()}
    result = jd.explain_job_description(
        "Required skills: JavaScript and React.", scores, title="Frontend Developer"
    )

    assert result["fit"] is None
    assert result["analysis_mode"] == "code_plus_ai"
    assert captured and captured[0]["fit"] is None


@pytest.mark.parametrize(
    "bad_explanation",
    [
        {**_valid_explanation(), "summary": "Kubernetes is a required skill."},
        {**_valid_explanation(), "summary": "This match is 999%."},
    ],
)
def test_invalid_qwen_skill_or_number_is_discarded(monkeypatch, bad_explanation):
    monkeypatch.setattr(jd.llm, "chat", lambda *_args, **_kwargs: bad_explanation)
    description = "Requirements:\nREST API and SQL are required."
    scores = _full_scores(74)
    code_result = jd.analyze_job_description(description, scores, title="Backend Developer")

    result = jd.explain_job_description(description, scores, title="Backend Developer")

    assert result["analysis_mode"] == "code_plus_ai"
    assert result["fit"] == code_result["fit"]
    assert result["summary"] == ""
    assert result["advice"]
    assert "Kubernetes" not in result["summary"]
    assert "999" not in result["summary"]


def test_qwen_validation_failure_gets_one_corrective_retry(monkeypatch):
    responses = [
        {"summary": "999%", "why": [], "advice": "999%", "roadmap": []},
        _valid_explanation(),
    ]
    sent_messages = []

    def fake_chat(messages, **_kwargs):
        sent_messages.append(messages)
        return responses.pop(0)

    monkeypatch.setattr(jd.llm, "chat", fake_chat)
    result = jd.explain_job_description(
        "Requirements:\nREST API and SQL are required.",
        _full_scores(74),
        title="Backend Developer",
    )

    assert result["analysis_mode"] == "code_plus_ai"
    assert result["summary"] == _valid_explanation()["summary"]
    assert len(sent_messages) == 2
    assert "failed validation" in sent_messages[1][0]["content"]


def test_explanation_accepts_correct_score_percent_and_short_roadmap():
    scores = _full_scores(74)
    scores["Backend"] = 60
    result = jd.analyze_job_description("REST API development is required.", scores, title="Backend Developer")
    explanation = {
        **_valid_explanation(),
        "summary": "Backend is partial at 60%.",
        "why": ["First, Backend is an area to improve."],
        "roadmap": [{"skill": "Backend", "steps": ["Design a route."]}],
        "extra_model_field": "ignored for forward compatibility",
    }

    cleaned = jd._validate_explanation(explanation, result, load_skill_synonyms())

    assert cleaned["summary"] == explanation["summary"]
    assert cleaned["roadmap"] == explanation["roadmap"]


@pytest.mark.parametrize(
    ("failure", "notice_fragment"),
    [
        (TimeoutError("local timeout"), "timed out"),
        ({"error": "invalid JSON"}, "invalid JSON"),
        (llm.LocalModelError("offline"), "local model unavailable"),
    ],
)
def test_qwen_failure_returns_same_code_numbers(monkeypatch, failure, notice_fragment):
    def fail_or_return(*_args, **_kwargs):
        if isinstance(failure, BaseException):
            raise failure
        return failure

    monkeypatch.setattr(jd.llm, "chat", fail_or_return)
    description = "Requirements:\nREST API and SQL are required."
    scores = _full_scores(74)
    code_result = jd.analyze_job_description(description, scores, title="Backend Developer")

    result = jd.explain_job_description(description, scores, title="Backend Developer")

    assert result["analysis_mode"] == "code_only"
    assert result["fit"] == code_result["fit"]
    assert result["verdict"] == code_result["verdict"]
    assert result["summary"].startswith("Your code-calculated fit for Backend Developer")
    assert any("Backend" in item for item in result["why"])
    assert result["advice"]
    assert notice_fragment in result["ai_notice"]


def test_qwen_failure_fallback_recommends_profile_partial_skills(monkeypatch):
    monkeypatch.setattr(jd.llm, "chat", lambda *_args, **_kwargs: {"error": "invalid JSON"})
    scores = _full_scores(80)
    scores.update({"Backend": 60, "Cloud": 45})

    result = jd.explain_job_description(
        "Requirements:\nREST API and cloud systems.",
        scores,
        title="Backend Developer",
    )

    assert result["analysis_mode"] == "code_only"
    assert any("Backend (60)" in item and "Cloud (45)" in item for item in result["why"])
    assert "Backend (60), Cloud (45)" in result["advice"]


def test_explanation_prompt_contains_only_the_reduced_factsheet(monkeypatch):
    captured: dict[str, Any] = {}

    def fake_chat(messages, **kwargs):
        captured["messages"] = messages
        captured["kwargs"] = kwargs
        return _valid_explanation()

    monkeypatch.setattr(jd.llm, "chat", fake_chat)
    scores = _full_scores(80)
    scores["Cloud"] = 99
    description = (
        "Requirements:\nBuild REST API services and use SQL databases.\n"
        "Internal marker: SECRET JD BODY TOKEN."
    )

    result = jd.explain_job_description(description, scores, title="Backend Developer")

    serialized_prompt = json.dumps(captured["messages"], ensure_ascii=False)
    user_facts = json.loads(captured["messages"][1]["content"])
    assert "SECRET JD BODY TOKEN" not in serialized_prompt
    assert "Cloud" not in serialized_prompt
    assert set(user_facts) == {"role", "fit", "verdict", "level_warning", "skills", "gap_skills", "evidence"}
    assert {item["skill"] for item in user_facts["skills"]} <= {"Backend", "DBMS"}
    assert {item["requirement"] for item in user_facts["skills"]} == {"must_have"}
    assert captured["kwargs"] == {
        "temperature": 0.2,
        "json_mode": True,
        "think": False,
        "timeout": 60,
        "keep_alive": "10m",
    }
    assert result["analysis_mode"] == "code_plus_ai"


def _register(client: TestClient, label: str) -> int:
    email = f"{label.lower()}-{secrets.token_hex(4)}@example.test"
    response = client.post(
        "/auth/register",
        json={"name": label, "email": email, "password": "Test-JD-Password-123!"},
    )
    assert response.status_code == 201, response.text
    return int(response.json()["id"])


def test_jd_endpoints_require_session_and_use_each_users_server_profile(monkeypatch):
    first_profile = _full_scores(80)
    second_profile = _full_scores(25)
    profiles: dict[int, dict[str, float | None]] = {}
    prompt_facts: list[dict[str, Any]] = []

    def load_session_profile(user_id: int):
        return {"skills": profiles[user_id]}

    def fake_chat(messages, **_kwargs):
        prompt_facts.append(json.loads(messages[1]["content"]))
        return _valid_explanation()

    monkeypatch.setattr(routes, "load_profile", load_session_profile)
    monkeypatch.setattr(jd.llm, "chat", fake_chat)
    payload = {
        "title": "Frontend Developer",
        "description": "Required skills:\nJavaScript and React are required.",
        "scores": {"JavaScript": 100, "React": 100},
    }

    with TestClient(app) as anonymous:
        assert anonymous.post("/phase2/jd/analyze", json=payload).status_code == 401
        assert anonymous.post("/phase2/jd/explain", json=payload).status_code == 401

    with TestClient(app) as first, TestClient(app) as second:
        first_id = _register(first, "JD First")
        second_id = _register(second, "JD Second")
        profiles[first_id] = first_profile
        profiles[second_id] = second_profile

        first_analysis = first.post("/phase2/jd/analyze", json=payload)
        second_analysis = second.post("/phase2/jd/analyze", json=payload)
        assert first_analysis.status_code == second_analysis.status_code == 200
        assert first_analysis.json()["fit"] != second_analysis.json()["fit"]

        first_explanation = first.post("/phase2/jd/explain", json=payload)
        second_explanation = second.post("/phase2/jd/explain", json=payload)
        assert first_explanation.status_code == second_explanation.status_code == 200
        assert first_explanation.json()["fit"] != second_explanation.json()["fit"]
        assert prompt_facts[-2]["skills"] != prompt_facts[-1]["skills"]
        assert all("scores" not in item for item in prompt_facts)
