"""JSearch preferences and matching tests using temporary SQLite and mocks only."""

from __future__ import annotations

import json
import os
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import httpx
import pytest
from fastapi.testclient import TestClient

os.environ["PYTHON_DOTENV_DISABLED"] = "1"


@pytest.fixture
def job_db(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    from app import db as database

    database_path = (tmp_path / "jobs-test.sqlite3").resolve()
    project_database = (Path(__file__).resolve().parents[1] / "app.db").resolve()
    assert database_path != project_database
    monkeypatch.setattr(database, "DB_PATH", database_path)
    database.init_db()
    return database


@pytest.fixture
def two_students(job_db, monkeypatch: pytest.MonkeyPatch):
    from app.main import app

    with TestClient(app) as first, TestClient(app) as second:
        first_registration = first.post(
            "/auth/register",
            json={
                "name": "Jobs Isolation One",
                "usn": "JOBSISO001",
                "email": "jobs-iso-one@example.invalid",
                "password": "JobsIsolation-One-123",
            },
        )
        second_registration = second.post(
            "/auth/register",
            json={
                "name": "Jobs Isolation Two",
                "usn": "JOBSISO002",
                "email": "jobs-iso-two@example.invalid",
                "password": "JobsIsolation-Two-123",
            },
        )
        assert first_registration.status_code == 201, first_registration.text
        assert second_registration.status_code == 201, second_registration.text
        yield {
            "first": first,
            "second": second,
            "first_id": first_registration.json()["id"],
            "second_id": second_registration.json()["id"],
            "database": job_db,
        }


def _sample_response() -> dict[str, Any]:
    sample_path = Path(__file__).resolve().parents[1] / "Docs" / "jsearch_sample_response.json"
    return json.loads(sample_path.read_text(encoding="utf-8"))


def _cached_record() -> dict[str, Any]:
    return {
        "source": "jsearch",
        "external_id": "cached-job-1",
        "title": "Junior Backend Developer",
        "company": "Example Employer",
        "location": "Bengaluru",
        "snippet": "Python, REST APIs, SQL databases",
        "url": "https://example.invalid/apply",
        "posted_at": (datetime.now(UTC) - timedelta(days=1)).isoformat(),
        "publisher": "LinkedIn",
        "employment_type": "FULLTIME",
        "fit": None,
    }


def _write_cache(database, jobs_module, query: str, *, fresh: bool, location: str = "Bengaluru", level: str = "fresher") -> None:
    age = timedelta(minutes=3) if fresh else timedelta(days=2)
    fetched_at = (datetime.now(UTC) - age).isoformat()
    key = jobs_module._cache_key(query, location, "in", level)
    connection = database.connect_db()
    try:
        with connection:
            connection.execute(
                "INSERT INTO job_cache (cache_key, response_json, fetched_at) VALUES (?, ?, ?)",
                (key, json.dumps([_cached_record()]), fetched_at),
            )
    finally:
        connection.close()


def test_preferences_use_session_identity_and_isolate_two_students(two_students):
    first = two_students["first"]
    second = two_students["second"]
    first_id = two_students["first_id"]
    second_id = two_students["second_id"]

    saved_first = first.put(
        "/phase2/jobs/preferences",
        json={
            "user_id": second_id,
            "roles": ["Backend Developer"],
            "keywords": "Python",
            "location": "Bengaluru",
            "level": "fresher",
        },
    )
    assert saved_first.status_code == 200, saved_first.text
    assert second.get("/phase2/jobs/preferences").json()["preferences"] is None

    saved_second = second.put(
        "/phase2/jobs/preferences",
        json={
            "user_id": first_id,
            "roles": ["Frontend Developer"],
            "keywords": "React",
            "location": "Mysuru",
            "level": "internship",
        },
    )
    assert saved_second.status_code == 200, saved_second.text
    assert first.get("/phase2/jobs/preferences").json()["preferences"] == {
        "roles": ["Backend Developer"],
        "keywords": "Python",
        "location": "Bengaluru",
        "level": "fresher",
    }
    assert second.get("/phase2/jobs/preferences").json()["preferences"] == {
        "roles": ["Frontend Developer"],
        "keywords": "React",
        "location": "Mysuru",
        "level": "internship",
    }


def test_preferences_reject_more_than_three_roles(two_students):
    response = two_students["first"].put(
        "/phase2/jobs/preferences",
        json={
            "roles": [
                "Backend Developer",
                "Frontend Developer",
                "Full Stack Developer",
                "Software Engineer",
            ]
        },
    )
    assert response.status_code == 422


def test_search_v2_maps_only_sample_fields_and_sends_required_request(monkeypatch: pytest.MonkeyPatch):
    from app import config
    from app.phase2 import jobs

    sample = _sample_response()
    assert {"status", "request_id", "parameters", "data"}.issubset(sample)
    assert isinstance(sample["data"].get("jobs"), list)
    mapped_fields = {
        "job_id",
        "job_title",
        "employer_name",
        "job_description",
        "job_apply_link",
        "job_city",
        "job_location",
        "job_posted_at_datetime_utc",
        "job_publisher",
        "job_employment_type",
        "job_is_remote",
        "job_min_salary",
        "job_max_salary",
        "job_highlights",
    }
    assert mapped_fields.issubset(sample["data"]["jobs"][0])

    class FakeResponse:
        status_code = 200

        def raise_for_status(self) -> None:
            return None

        def json(self) -> dict[str, Any]:
            return sample

    calls: list[dict[str, Any]] = []

    def fake_get(url: str, **kwargs: Any) -> FakeResponse:
        calls.append({"url": url, **kwargs})
        return FakeResponse()

    monkeypatch.setenv("JSEARCH_API_KEY", "fixture-only-key")
    monkeypatch.setattr(jobs.httpx, "get", fake_get)
    mapped = jobs._search("backend developer fresher in Bengaluru", "in")

    assert len(calls) == 1
    call = calls[0]
    assert call["url"].endswith("/search-v2")
    assert call["headers"] == {"x-api-key": "fixture-only-key"}
    assert call["params"] == {
        "query": "backend developer fresher in Bengaluru",
        "country": "in",
        "num_pages": 1,
        "date_posted": "month",
    }
    assert "page" not in call["params"] and "cursor" not in call["params"]
    assert call["timeout"] >= 30
    assert mapped[0]["external_id"] == str(sample["data"]["jobs"][0]["job_id"])
    assert mapped[0]["title"] == sample["data"]["jobs"][0]["job_title"]
    assert mapped[0]["company"] == sample["data"]["jobs"][0]["employer_name"]
    assert mapped[0]["publisher"] == sample["data"]["jobs"][0]["job_publisher"]
    cleaned_description = jobs._clean_text(sample["data"]["jobs"][0]["job_description"], 8000)
    assert mapped[0]["description"] == cleaned_description
    assert len(mapped[0]["description"]) <= 8000
    assert len(mapped[0]["snippet"]) <= 400
    assert mapped[0]["description"].startswith(mapped[0]["snippet"])
    assert "Python" in mapped[0]["description"]
    assert mapped[0]["url"] == sample["data"]["jobs"][0]["job_apply_link"]
    assert mapped[0]["city"] == sample["data"]["jobs"][0]["job_city"]
    assert mapped[0]["location"] == sample["data"]["jobs"][0]["job_location"]
    assert mapped[0]["posted_at"] == sample["data"]["jobs"][0]["job_posted_at_datetime_utc"]
    assert mapped[0]["employment_type"] == sample["data"]["jobs"][0]["job_employment_type"]
    assert mapped[0]["is_remote"] == sample["data"]["jobs"][0]["job_is_remote"]
    assert mapped[0]["min_salary"] == sample["data"]["jobs"][0]["job_min_salary"]
    assert mapped[0]["max_salary"] == sample["data"]["jobs"][0]["job_max_salary"]
    assert mapped[0]["highlights"] == sample["data"]["jobs"][0]["job_highlights"]
    assert config.get_jsearch_api_key() == "fixture-only-key"

    jobs._search("backend developer fresher in Bengaluru", "in", cursor="next-page", raw_response=True)
    assert calls[1]["params"] == {
        "query": "backend developer fresher in Bengaluru",
        "country": "in",
        "num_pages": 1,
        "date_posted": "month",
        "cursor": "next-page",
    }
    assert "page" not in calls[1]["params"]


def test_matcher_uses_full_cleaned_description_not_the_display_snippet(monkeypatch: pytest.MonkeyPatch):
    from app.phase2 import matcher

    role = {
        "role": "Backend Developer",
        "title_keywords": ["Backend Developer"],
        "weights": {"Backend": 1.0},
    }
    monkeypatch.setattr(matcher, "fit_role", lambda *_args: (80, ["Backend"]))
    monkeypatch.setattr(matcher, "skill_score", lambda _value: 75)

    result = matcher.score_job(
        {
            "title": "Backend Developer",
            "description": "Python is used to build the backend service.",
            "snippet": "Unrelated summary without the skill term.",
        },
        {"Backend": 75},
        target=60,
        roles=[role],
        synonyms={"Backend": ["Python"]},
    )

    assert result is not None
    assert result["skill_hits"] == ["Backend"]


def test_real_sample_jobs_keep_complete_distinct_ids():
    from app.phase2.jobs import _normalize_job

    sample_jobs = _sample_response()["data"]["jobs"][:2]
    normalized = [_normalize_job(item) for item in sample_jobs]

    assert all(item is not None for item in normalized)
    expected_ids = [str(item["job_id"]) for item in sample_jobs]
    normalized_ids = [item["external_id"] for item in normalized if item is not None]
    assert normalized_ids == expected_ids
    assert all(len(job_id) > 200 for job_id in normalized_ids)
    assert len(set(normalized_ids)) == len(sample_jobs)


@pytest.mark.parametrize("raw", ['"quoted-fixture-key"', "'quoted-fixture-key'", "quoted-fixture-key"])
def test_jsearch_key_accepts_quoted_and_unquoted_values(monkeypatch: pytest.MonkeyPatch, raw: str):
    from app.config import get_jsearch_api_key

    monkeypatch.setenv("JSEARCH_API_KEY", f"  {raw}  ")
    assert get_jsearch_api_key() == "quoted-fixture-key"


def test_query_builder_uses_role_keywords_location_and_level():
    from app.phase2.jobs import _build_query, _cache_key

    role = {
        "role": "Backend Developer",
        "search_queries": ["backend developer fresher", "node.js developer fresher", "backend intern"],
    }
    assert _build_query(role, "Python SQL", "Bengaluru", "fresher") == "backend developer fresher Python SQL in Bengaluru"
    assert _build_query(role, "Python", "Mysuru", "internship") == "backend intern Python in Mysuru"
    base_key = _cache_key("backend developer fresher", "Bengaluru", "in", "fresher")
    assert base_key != _cache_key("backend developer fresher", "Mysuru", "in", "fresher")
    assert base_key != _cache_key("backend developer fresher", "Bengaluru", "in", "internship")
    assert base_key != _cache_key("backend developer fresher", "Bengaluru", "us", "fresher")


def test_cache_key_is_stable_for_the_full_24_hour_cache_window():
    from app.phase2.jobs import _cache_key

    key = _cache_key("backend developer fresher", "Bengaluru", "in", "fresher")
    assert key == _cache_key(" backend   developer fresher ", "Bengaluru", "in", "fresher")


def test_normalizer_cleans_provider_text_and_rejects_unsafe_urls():
    from app.phase2.jobs import _normalize_job

    normalized = _normalize_job(
        {
            "job_id": " job-1 ",
            "job_title": "  Backend <b>Developer</b>\n",
            "employer_name": "Example &amp; Co",
            "job_description": "<script>ignore()</script><p>Build APIs &amp; services.</p>",
            "job_apply_link": "javascript:alert(1)",
            "job_city": "Bengaluru\x00",
            "job_location": "Bengaluru, Karnataka",
            "job_posted_at_datetime_utc": "2026-10-18T00:00:00Z",
            "job_publisher": "LinkedIn",
            "job_employment_type": "FULLTIME",
            "job_is_remote": True,
            "job_min_salary": "500000",
            "job_max_salary": float("inf"),
            "job_highlights": {"Qualifications": ["<b>Python</b>"]},
        }
    )

    assert normalized is not None
    assert normalized["title"] == "Backend Developer"
    assert normalized["company"] == "Example & Co"
    assert normalized["description"] == "Build APIs & services."
    assert normalized["snippet"] == "Build APIs & services."
    assert normalized["url"] == ""
    assert normalized["city"] == "Bengaluru"
    assert normalized["is_remote"] is True
    assert normalized["min_salary"] == 500000
    assert normalized["max_salary"] is None
    assert normalized["highlights"] == {"Qualifications": ["Python"]}


@pytest.mark.parametrize(
    ("title", "description"),
    [
        ("AEM Frontend Developer (5+ Years)", ""),
        ("Frontend Developer", "Requires 5+ years"),
        ("Frontend Developer", "Experience: 3-5 years"),
        ("Frontend Developer", "Experience: 7-12 years"),
        ("Frontend Developer", "minimum 3 years of experience"),
        ("Frontend Developer", "at least 4 years of experience"),
        ("Frontend Developer", "5 years of experience required"),
    ],
)
def test_entry_level_filters_three_year_experience_requirements(title: str, description: str):
    from app.phase2.jobs import _level_matches

    job = {"title": title, "description": description}
    assert not _level_matches(job, "fresher")
    assert not _level_matches(job, "internship")


def test_entry_level_experience_filter_uses_first_800_description_characters():
    from app.phase2.jobs import _level_matches

    assert _level_matches(
        {"title": "Junior Frontend Developer", "description": ("x " * 401) + "minimum 5 years"},
        "fresher",
    )
    assert _level_matches(
        {"title": "Junior Frontend Developer", "description": "2 years of experience"},
        "internship",
    )


def test_real_sample_experience_posting_is_filtered_for_entry_level():
    from app.phase2.jobs import _level_matches, _normalize_job

    raw = next(
        item
        for item in _sample_response()["data"]["jobs"]
        if item["job_title"] == "Python Developer (7-12 Years)"
    )
    normalized = _normalize_job(raw)
    assert normalized is not None
    assert not _level_matches(normalized, "fresher")
    assert not _level_matches(normalized, "internship")


@pytest.mark.parametrize("cache_hit", [False, True], ids=["live-result", "cache-hit"])
def test_entry_level_experience_filter_applies_to_live_and_cached_results(job_db, monkeypatch: pytest.MonkeyPatch, cache_hit: bool):
    from app.phase2 import jobs

    raw_sample = next(
        item
        for item in _sample_response()["data"]["jobs"]
        if item["job_title"] == "Python Developer (7-12 Years)"
    )
    senior = jobs._normalize_job(raw_sample)
    junior = jobs._normalize_job(
        {
            "job_id": "junior-frontend-1",
            "job_title": "Junior Frontend Developer",
            "job_description": "Build accessible interfaces with JavaScript and Python.",
            "job_posted_at_datetime_utc": (datetime.now(UTC) - timedelta(days=1)).isoformat(),
            "job_employment_type": "FULLTIME",
        }
    )
    assert senior is not None and junior is not None
    query = "frontend developer fresher"
    if cache_hit:
        cache_key = jobs._cache_key(query, "Bengaluru", "in", "fresher")
        connection = job_db.connect_db()
        try:
            with connection:
                connection.execute(
                    "INSERT INTO job_cache (cache_key, response_json, fetched_at) VALUES (?, ?, ?)",
                    (cache_key, json.dumps([senior, junior]), datetime.now(UTC).isoformat()),
                )
        finally:
            connection.close()
    else:
        monkeypatch.setattr(jobs, "_search", lambda *_args, **_kwargs: [senior, junior])

    records, error = jobs._fetch_query(query, [0], location="Bengaluru", level="fresher")
    assert error is None
    assert [job["external_id"] for job in records] == [junior["external_id"]]


def test_demo_mode_uses_snapshot_and_never_calls_jsearch(job_db, monkeypatch: pytest.MonkeyPatch, tmp_path: Path):
    from app.phase2 import jobs

    raw_sample = next(
        item
        for item in _sample_response()["data"]["jobs"]
        if item["job_title"] == "Python Developer (7-12 Years)"
    )
    senior = jobs._normalize_job(raw_sample)
    assert senior is not None
    snapshot_path = tmp_path / "jobs_snapshot.json"
    snapshot_path.write_text(
        json.dumps(
            {
                "captured_at": "2026-10-18T12:00:00+00:00",
                "jobs": [
                    senior,
                    {
                        "source": "jsearch",
                        "external_id": "junior-demo-1",
                        "title": "Junior Backend Developer",
                        "role": "Backend Developer",
                        "company": "Example",
                        "location": "Bengaluru",
                        "description": "Build Python services.",
                        "snippet": "Build Python services.",
                        "url": "",
                        "posted_at": "2026-10-17T12:00:00+00:00",
                        "publisher": "LinkedIn",
                        "sample_data": False,
                    },
                ],
            }
        ),
        encoding="utf-8",
    )
    monkeypatch.setattr(jobs, "DEMO_SNAPSHOT_PATH", snapshot_path)
    monkeypatch.setenv("JOB_DEMO_MODE", "1")
    monkeypatch.setattr(jobs, "JOB_FRESH_DAYS", 7)
    monkeypatch.setattr(jobs, "JOB_MAX_AGE_DAYS", 15)
    monkeypatch.setenv("JSEARCH_API_KEY", "fixture-only-key")
    monkeypatch.setattr(jobs, "load_profile", lambda _user_id: {"skills": {}})
    monkeypatch.setattr(jobs, "get_job_preferences", lambda _user_id: None)
    monkeypatch.setattr(jobs.httpx, "get", lambda *_args, **_kwargs: pytest.fail("demo mode made an HTTP request"))

    result = jobs.find_jobs(501)

    assert result["banner"] == (
        "Saved real results captured on 2026-10-18; ages as of 2026-10-18. "
        "Snapshot reason: demo_mode. Match scores are calculated live for your profile."
    )
    assert result["source"] == "snapshot"
    assert result["snapshot_reason"] == "demo_mode"
    assert [job["external_id"] for job in result["jobs"]] == ["junior-demo-1"]
    with pytest.raises(RuntimeError, match="disabled in demo mode"):
        jobs._search("frontend developer fresher")


def _demo_snapshot_response(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, snapshot_jobs, selected_roles, source_mode=None):
    from app.phase2 import jobs

    monkeypatch.setattr(jobs, "JOB_FRESH_DAYS", 7)
    monkeypatch.setattr(jobs, "JOB_MAX_AGE_DAYS", 15)
    snapshot_path = tmp_path / "role-filter-snapshot.json"
    normalized_jobs = [
        {"posted_at": "2026-10-17T12:00:00+00:00", **job}
        for job in snapshot_jobs
    ]
    snapshot_path.write_text(
        json.dumps({"captured_at": "2026-10-18", "jobs": normalized_jobs}),
        encoding="utf-8",
    )
    monkeypatch.setattr(jobs, "DEMO_SNAPSHOT_PATH", snapshot_path)
    return jobs._demo_snapshot_result(
        {},
        0,
        level="fresher",
        selected_roles=selected_roles,
        source_mode=source_mode or jobs.JOB_DEFAULT_SOURCE_MODE,
    )


def test_demo_snapshot_untagged_jobs_match_every_selected_role(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    legacy_job = {
        "provider": "jsearch",
        "external_id": "legacy-untagged-1",
        "title": "Junior Frontend Developer",
        "company": "Example",
        "description": "Build frontend applications.",
        "publisher": "LinkedIn",
        "sample_data": False,
    }
    for role_name in ("Frontend Developer", "Backend Developer"):
        result = _demo_snapshot_response(tmp_path, monkeypatch, [legacy_job], [role_name])
        assert [job["external_id"] for job in result["jobs"]] == ["legacy-untagged-1"]
        assert "notice" not in result


def test_demo_snapshot_tagged_jobs_filter_by_role(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    snapshot_jobs = [
        {
            "provider": "jsearch",
            "external_id": "tagged-frontend-1",
            "title": "Frontend Developer",
            "role": "Frontend Developer",
            "description": "Build frontend applications.",
            "publisher": "LinkedIn",
            "sample_data": False,
        },
        {
            "provider": "jsearch",
            "external_id": "tagged-backend-1",
            "title": "Backend Developer",
            "role": "Backend Developer",
            "description": "Build backend services.",
            "publisher": "LinkedIn",
            "sample_data": False,
        },
    ]
    result = _demo_snapshot_response(tmp_path, monkeypatch, snapshot_jobs, ["Frontend Developer"])
    assert [job["external_id"] for job in result["jobs"]] == ["tagged-frontend-1"]
    assert "notice" not in result


def test_demo_snapshot_keeps_publishers_unfiltered_in_all_sources_mode(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    snapshot_jobs = [
        {
            "provider": "jsearch",
            "external_id": "snapshot-linkedin-1",
            "title": "Frontend Developer",
            "role": "Frontend Developer",
            "description": "Build frontend applications.",
            "publisher": "LinkedIn",
            "sample_data": False,
        },
        {
            "provider": "jsearch",
            "external_id": "snapshot-foundit-1",
            "title": "Frontend Engineer",
            "role": "Frontend Developer",
            "description": "Build frontend interfaces.",
            "publisher": "Foundit",
            "sample_data": False,
        },
    ]
    result = _demo_snapshot_response(
        tmp_path,
        monkeypatch,
        snapshot_jobs,
        ["Frontend Developer"],
        source_mode="all",
    )
    assert {job["external_id"] for job in result["jobs"]} == {"snapshot-linkedin-1", "snapshot-foundit-1"}


def test_demo_snapshot_notice_only_reports_selected_roles_without_tagged_jobs(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
):
    snapshot_jobs = [
        {
            "provider": "jsearch",
            "external_id": "tagged-frontend-2",
            "title": "Frontend Developer",
            "role": "Frontend Developer",
            "description": "Build frontend applications.",
            "publisher": "LinkedIn",
            "sample_data": False,
        },
        {
            "provider": "jsearch",
            "external_id": "legacy-untagged-2",
            "title": "Junior Backend Developer",
            "description": "Build backend services.",
            "publisher": "LinkedIn",
            "sample_data": False,
        },
    ]
    result = _demo_snapshot_response(
        tmp_path,
        monkeypatch,
        snapshot_jobs,
        ["Frontend Developer", "Backend Developer"],
    )
    assert result["banner"] == (
        "Saved real results captured on 2026-10-18; ages as of 2026-10-18. "
        "Snapshot reason: demo_mode. Match scores are calculated live for your profile."
    )
    assert result["notice"] == "No saved jobs for: Backend Developer."


def test_quota_reservations_protect_cap_without_prematurely_counting_calls(job_db, monkeypatch: pytest.MonkeyPatch):
    from app.phase2 import jobs

    monkeypatch.setattr(jobs, "JSEARCH_DAILY_CAP", 1)
    monkeypatch.setattr(jobs, "JSEARCH_MONTHLY_CAP", 1)
    reservation = jobs._reserve_api_call()
    assert reservation
    assert jobs._reserve_api_call() is None

    connection = job_db.connect_db()
    try:
        assert connection.execute("SELECT COUNT(*) FROM api_usage").fetchone()[0] == 0
        assert connection.execute("SELECT COUNT(*) FROM api_usage_reservations").fetchone()[0] == 1
    finally:
        connection.close()

    jobs._finish_api_call(reservation, sent=False)
    connection = job_db.connect_db()
    try:
        assert connection.execute("SELECT COUNT(*) FROM api_usage").fetchone()[0] == 0
        assert connection.execute("SELECT COUNT(*) FROM api_usage_reservations").fetchone()[0] == 0
    finally:
        connection.close()


@pytest.mark.parametrize(
    ("failure", "expected_calls"),
    [
        (
            httpx.ConnectError(
                "connection refused",
                request=httpx.Request("GET", "https://api.example.invalid"),
            ),
            0,
        ),
        (
            httpx.HTTPStatusError(
                "429",
                request=httpx.Request("GET", "https://api.example.invalid"),
                response=httpx.Response(429, request=httpx.Request("GET", "https://api.example.invalid")),
            ),
            1,
        ),
    ],
    ids=["connect-failure-not-counted", "provider-response-counted"],
)
def test_quota_counts_sent_requests_only(job_db, monkeypatch: pytest.MonkeyPatch, failure: Exception, expected_calls: int):
    from app.phase2 import jobs

    monkeypatch.setattr(jobs, "_search", lambda *_args, **_kwargs: (_ for _ in ()).throw(failure))
    jobs._fetch_query("backend developer fresher", [0])
    connection = job_db.connect_db()
    try:
        row = connection.execute("SELECT COALESCE(SUM(calls), 0) FROM api_usage WHERE provider = ?", (jobs.PROVIDER,)).fetchone()
        pending = connection.execute("SELECT COUNT(*) FROM api_usage_reservations").fetchone()[0]
    finally:
        connection.close()
    assert row[0] == expected_calls
    assert pending == 0


def test_fresh_cache_hit_does_not_call_provider(job_db, monkeypatch: pytest.MonkeyPatch):
    from app.phase2 import jobs

    query = "backend developer fresher in Bengaluru"
    _write_cache(job_db, jobs, query, fresh=True)
    monkeypatch.setattr(jobs, "_search", lambda *_args, **_kwargs: pytest.fail("cache hit called provider"))
    hits = [0]
    records, error = jobs._fetch_query(query, hits, location="Bengaluru", level="fresher")
    assert records[0]["external_id"] == "cached-job-1"
    assert error is None
    assert hits == [1]


@pytest.mark.parametrize(
    ("daily_cap", "monthly_cap"),
    [(0, 180), (6, 0)],
    ids=["daily-cap", "monthly-cap"],
)
def test_daily_and_monthly_caps_use_stale_cache_without_call(
    job_db,
    monkeypatch: pytest.MonkeyPatch,
    daily_cap: int,
    monthly_cap: int,
):
    from app.phase2 import jobs

    query = "backend developer fresher in Bengaluru"
    _write_cache(job_db, jobs, query, fresh=False)
    monkeypatch.setattr(jobs, "JSEARCH_DAILY_CAP", daily_cap)
    monkeypatch.setattr(jobs, "JSEARCH_MONTHLY_CAP", monthly_cap)
    monkeypatch.setattr(jobs, "_search", lambda *_args, **_kwargs: pytest.fail("capped search called provider"))
    hits = [0]
    records, error = jobs._fetch_query(query, hits, location="Bengaluru", level="fresher")
    assert records[0]["external_id"] == "cached-job-1"
    assert error is not None
    assert hits == [1]


def test_cap_without_cache_returns_sample_listing_without_provider_call(job_db, monkeypatch: pytest.MonkeyPatch):
    from app.phase2 import jobs

    scores = {name: {"score": 72} for name in ("Backend", "DBMS", "JavaScript", "DSA", "Coding")}
    monkeypatch.setenv("JSEARCH_API_KEY", "fixture-only-key")
    monkeypatch.setattr(jobs, "JSEARCH_DAILY_CAP", 0)
    monkeypatch.setattr(jobs, "load_profile", lambda _user_id: {"skills": scores})
    monkeypatch.setattr(jobs, "_search", lambda *_args, **_kwargs: pytest.fail("capped search called provider"))
    monkeypatch.setattr(jobs.time, "sleep", lambda *_args: None)
    result = jobs.find_jobs(79)
    assert result["sample_data"] is True
    assert all(job["sample_data"] for job in result["jobs"])
    assert "sample" in result["banner"].casefold()
    assert "fixture-only-key" not in json.dumps(result)


@pytest.mark.parametrize("cache_hit", [False, True], ids=["live-result", "cache-hit"])
def test_find_jobs_marks_non_sample_results_on_every_success_path(
    job_db,
    monkeypatch: pytest.MonkeyPatch,
    cache_hit: bool,
):
    from app.phase2 import jobs

    scores = {name: {"score": 72} for name in ("Backend", "DBMS", "JavaScript", "DSA", "Coding")}
    monkeypatch.setenv("JSEARCH_API_KEY", "fixture-only-key")
    monkeypatch.setattr(jobs, "load_profile", lambda _user_id: {"skills": scores})
    monkeypatch.setattr(
        jobs,
        "get_job_preferences",
        lambda _user_id: {"roles": [], "keywords": "", "location": "Bengaluru", "level": "fresher"},
    )
    monkeypatch.setattr(
        jobs,
        "rank_roles",
        lambda _scores: [{"role": "Backend Developer", "eligible": True, "search_queries": ["backend developer fresher"]}],
    )
    monkeypatch.setattr(jobs, "load_role_templates", lambda: (None, []))
    monkeypatch.setattr(
        jobs,
        "rank_jobs",
        lambda records, _scores: [
            {**record, "fit": None, "matched_skills": [], "missing_skills": [], "group": "Unscored"}
            for record in records
        ],
    )

    def fetch(_query, cache_hits, **_kwargs):
        if cache_hit:
            cache_hits[0] += 1
        else:
            _kwargs["live_request_count"][0] += 1
        return [_cached_record()], None

    monkeypatch.setattr(jobs, "_fetch_query", fetch)
    result = jobs.find_jobs(42)

    assert {"jobs", "banner", "cache_hits", "attribution", "sample_data"} <= result.keys()
    assert {"source", "snapshot_reason", "capture_date", "age_groups"} <= result.keys()
    assert result["sample_data"] is False
    assert result["cache_hits"] == int(cache_hit)
    assert result["source"] == ("cache" if cache_hit else "live")
    assert result["snapshot_reason"] is None


@pytest.mark.parametrize(
    "failure",
    [
        httpx.TimeoutException("timeout"),
        httpx.HTTPStatusError(
            "403",
            request=httpx.Request("GET", "https://api.example.invalid"),
            response=httpx.Response(403, request=httpx.Request("GET", "https://api.example.invalid")),
        ),
        httpx.HTTPStatusError(
            "429",
            request=httpx.Request("GET", "https://api.example.invalid"),
            response=httpx.Response(429, request=httpx.Request("GET", "https://api.example.invalid")),
        ),
        httpx.HTTPStatusError(
            "500",
            request=httpx.Request("GET", "https://api.example.invalid"),
            response=httpx.Response(500, request=httpx.Request("GET", "https://api.example.invalid")),
        ),
        ValueError("unexpected envelope"),
    ],
    ids=["timeout", "403", "429", "5xx", "unexpected-envelope"],
)
def test_provider_errors_return_labeled_sample_fallback(job_db, monkeypatch: pytest.MonkeyPatch, failure: Exception):
    from app.phase2 import jobs

    scores = {name: {"score": 72} for name in ("Backend", "DBMS", "JavaScript", "DSA", "Coding")}
    monkeypatch.setenv("JSEARCH_API_KEY", "fixture-only-key")
    monkeypatch.setattr(jobs, "load_profile", lambda _user_id: {"skills": scores})
    monkeypatch.setattr(jobs, "_search", lambda *_args, **_kwargs: (_ for _ in ()).throw(failure))
    monkeypatch.setattr(jobs.time, "sleep", lambda *_args: None)
    result = jobs.find_jobs(77)
    assert result["sample_data"] is True
    assert result["jobs"]
    assert "sample" in result["banner"].casefold() or "showing cached or sample" in result["banner"].casefold()
    assert all(job["sample_data"] for job in result["jobs"])
    assert {"mode", "source_mode", "counts", "dropped", "raw_count", "switch_hint"} <= result.keys()
    assert result["raw_count"] == result["result_count"] + sum(result["dropped"].values())


def test_missing_key_is_labeled_sample_data_and_no_saved_search_shape_changes(job_db, monkeypatch: pytest.MonkeyPatch):
    from app.phase2 import jobs

    monkeypatch.delenv("JSEARCH_API_KEY", raising=False)
    monkeypatch.setattr(jobs, "load_profile", lambda _user_id: {"skills": {}})
    monkeypatch.setattr(jobs, "_search", lambda *_args, **_kwargs: pytest.fail("missing key called provider"))
    result = jobs.find_jobs(88)
    assert {"jobs", "banner", "cache_hits", "attribution", "sample_data", "source", "snapshot_reason"} <= result.keys()
    assert result["sample_data"] is True
    assert "not live" in result["banner"].casefold()
    assert all(job["fit"] is None for job in result["jobs"])
    assert {"mode", "source_mode", "counts", "dropped", "raw_count", "switch_hint"} <= result.keys()
    assert result["raw_count"] == result["result_count"] + sum(result["dropped"].values())


def test_find_jobs_keeps_results_and_scores_isolated_per_user(two_students, monkeypatch: pytest.MonkeyPatch):
    from app.phase2 import jobs

    first_id = two_students["first_id"]
    second_id = two_students["second_id"]
    shared_preferences = {
        "roles": ["Backend Developer"],
        "keywords": "Python",
        "location": "Bengaluru",
        "level": "fresher",
    }
    for client in (two_students["first"], two_students["second"]):
        response = client.put("/phase2/jobs/preferences", json=shared_preferences)
        assert response.status_code == 200, response.text

    first_scores = {name: {"score": 75} for name in ("Backend", "DBMS", "JavaScript", "DSA", "Coding")}
    monkeypatch.setenv("JSEARCH_API_KEY", "fixture-only-key")
    monkeypatch.setattr(
        jobs,
        "load_profile",
        lambda user_id: {"skills": first_scores if user_id == first_id else {}},
    )
    provider_calls: list[str] = []

    def fake_search(query: str, _country: str = "in", **_kwargs):
        provider_calls.append(query)
        return [_cached_record()]

    monkeypatch.setattr(jobs, "_search", fake_search)
    monkeypatch.setattr(jobs.time, "sleep", lambda *_args: None)

    first_result = two_students["first"].post("/phase2/jobs/find")
    second_result = two_students["second"].post("/phase2/jobs/find")
    assert first_result.status_code == 200, first_result.text
    assert second_result.status_code == 200, second_result.text
    first_job = first_result.json()["jobs"][0]
    second_job = second_result.json()["jobs"][0]
    assert first_job["fit"] is not None
    assert second_job["fit"] is None
    assert first_result.json()["searched_for"].startswith("Searching for: Backend Developer")
    assert len(provider_calls) == 1

    connection = two_students["database"].connect_db()
    try:
        matched_users = [row["user_id"] for row in connection.execute("SELECT user_id FROM match_results")]
    finally:
        connection.close()
    assert matched_users == [first_id]


def test_credible_source_allowlist_classifies_publishers_and_apply_options():
    from app.phase2 import jobs

    raw = next(
        item for item in _sample_response()["data"]["jobs"]
        if item.get("job_publisher") == "LinkedIn"
    )
    normalized = jobs._normalize_job(raw)
    assert normalized is not None
    by_publisher, publisher_counts = jobs._filter_by_mode([normalized], source_mode="credible")
    assert by_publisher and "LinkedIn" in by_publisher[0]["matched_sources"]
    assert "LinkedIn" in by_publisher[0]["credible_sources"]
    assert {item["name"]: item["count"] for item in publisher_counts}["LinkedIn"] == 1

    option_only = {
        **normalized,
        "external_id": "fixture-apply-option-source",
        "publisher": "Unlisted Aggregator",
        "apply_options": [{"publisher": "Foundit", "apply_link": "https://foundit.example/apply", "is_direct": False}],
    }
    from_option, _counts = jobs._filter_by_mode([option_only], source_mode="credible")
    assert from_option and from_option[0]["verified_source"] == "Foundit"
    unknown_board = {**normalized, "publisher": "Unknown Board"}
    assert jobs._filter_by_mode([unknown_board], source_mode="all")[0]
    assert not jobs._filter_by_mode([unknown_board], source_mode="credible")[0]


def test_company_site_source_requires_a_direct_apply_option():
    from app.phase2 import jobs

    direct = {
        "external_id": "direct-source-1",
        "publisher": "Unknown Board",
        "apply_options": [{"publisher": "Acme Careers", "apply_link": "https://acme.example/jobs", "is_direct": True}],
    }
    indirect = {**direct, "external_id": "direct-source-2", "apply_options": [{**direct["apply_options"][0], "is_direct": False}]}
    direct_matches, _direct_sources = jobs._filter_by_mode([direct], source_mode="all")
    assert direct_matches
    assert direct_matches[0]["source_trust"] == "company_direct"
    assert jobs._filter_by_mode([direct], source_mode="credible")[0]
    assert jobs._filter_by_mode([indirect], source_mode="all")[0]
    assert not jobs._filter_by_mode([indirect], source_mode="credible")[0]


def test_unsafe_link_is_flagged_hide_phrase_is_dropped_and_older_is_opt_in(monkeypatch: pytest.MonkeyPatch):
    from app.phase2 import jobs

    now = datetime.now(UTC)
    base = {
        "external_id": "unsafe-link-1",
        "title": "Junior Software Developer",
        "company": "Example",
        "publisher": "LinkedIn",
        "url": "https://bit.ly/example",
        "description": "Build Python services.",
        "posted_at": (now - timedelta(days=2)).isoformat(),
    }
    prepared = jobs._prepare_job_for_search(base, now, "fresher")
    assert prepared and prepared["trust_warning"] is True
    assert jobs._prepare_job_for_search({**base, "description": "Pay to apply for this job."}, now, "fresher") is None
    older = {**base, "posted_at": (now - timedelta(days=20)).isoformat()}
    assert jobs._with_age_bucket(older, now, include_older=False) is None
    assert jobs._with_age_bucket(older, now, include_older=True)["age_bucket"] == "Older (16 to 30 days)"
    monkeypatch.setattr(jobs, "JOB_ALLOW_OLDER_FALLBACK", False)


def test_minimum_results_loop_pages_roles_round_robin_and_respects_click_quota(job_db, monkeypatch: pytest.MonkeyPatch):
    from app.phase2 import jobs

    monkeypatch.delenv("JOB_DEMO_MODE", raising=False)
    monkeypatch.setenv("JSEARCH_API_KEY", "fixture-only-key")
    monkeypatch.setattr(jobs, "JOB_MIN_RESULTS", 10)
    monkeypatch.setattr(jobs, "JOB_MAX_EXTRA_PAGES", 2)
    monkeypatch.setattr(jobs, "JOB_MAX_REQUESTS_PER_CLICK", 6)
    monkeypatch.setattr(jobs.time, "sleep", lambda *_args: None)
    roles = [
        {"role": name, "search_queries": [query]}
        for name, query in (
            ("Frontend Developer", "frontend developer fresher"),
            ("Full Stack Developer", "full stack developer fresher"),
            ("Backend Developer", "backend developer fresher"),
        )
    ]
    monkeypatch.setattr(jobs, "load_role_templates", lambda: (60, roles))
    monkeypatch.setattr(
        jobs,
        "load_profile",
        lambda _user_id: {"skills": {name: {"score": 75} for name in ("JavaScript", "React", "Backend", "DBMS")}},
    )
    monkeypatch.setattr(
        jobs,
        "get_job_preferences",
        lambda _user_id: {"roles": [role["role"] for role in roles], "keywords": "", "location": "Bengaluru", "level": "fresher"},
    )
    monkeypatch.setattr(
        jobs,
        "rank_jobs",
        lambda records, _scores: [
            {**record, "fit": 75, "matched_skills": ["JavaScript"], "missing_skills": [], "group": "Top matches"}
            for record in records
        ],
    )
    actual_requests: list[tuple[str, int]] = []

    def fake_fetch(query, _cache_hits, **kwargs):
        page_number = kwargs["start_page"]
        role_name = next(role["role"] for role in roles if role["role"].split()[0].casefold() in query.casefold())
        request_count = kwargs["live_request_count"]
        if request_count[0] >= kwargs["request_budget"]:
            return [], "JSearch per-click request budget reached.", None
        request_count[0] += 1
        actual_requests.append((role_name, page_number))
        now = datetime.now(UTC)
        record = {
            "source": "jsearch",
            "external_id": f"{role_name}-{page_number}",
            "title": f"{role_name} Role {page_number}",
            "company": f"Company {role_name} {page_number}",
            "publisher": "LinkedIn",
            "description": "Build applications using JavaScript and databases.",
            "snippet": "Build applications using JavaScript and databases.",
            "url": "https://linkedin.example/jobs/" + str(page_number),
            "posted_at": (now - timedelta(days=2)).isoformat(),
        }
        next_cursor = f"{role_name}-page-{page_number + 1}" if page_number < 3 else None
        return [record], None, next_cursor

    monkeypatch.setattr(jobs, "_fetch_query", fake_fetch)
    result = jobs.find_jobs(901)

    assert result["requests_used"] == 6
    assert len(actual_requests) == 6
    assert {role: sum(request_role == role for request_role, _page in actual_requests) for role in (item["role"] for item in roles)} == {
        item["role"]: 2 for item in roles
    }
    assert [page for _role, page in actual_requests] == [1, 1, 1, 2, 2, 2]
    assert result["target_min"] == 10
    assert result["result_count"] < result["target_min"]
    assert result["shortfall_reason"] == "request_budget"
    assert result["sample_data"] is False


def test_source_mode_search_is_cache_only_and_has_additive_metadata(job_db, monkeypatch: pytest.MonkeyPatch):
    from app.phase2 import jobs

    monkeypatch.delenv("JOB_DEMO_MODE", raising=False)
    monkeypatch.setenv("JSEARCH_API_KEY", "fixture-only-key")
    roles = [{"role": "Frontend Developer", "search_queries": ["frontend developer fresher"]}]
    monkeypatch.setattr(jobs, "load_role_templates", lambda: (60, roles))
    monkeypatch.setattr(jobs, "load_profile", lambda _user_id: {"skills": {"JavaScript": {"score": 70}}})
    monkeypatch.setattr(
        jobs,
        "get_job_preferences",
        lambda _user_id: {"roles": ["Frontend Developer"], "keywords": "", "location": "Bengaluru", "level": "fresher"},
    )
    query = "frontend developer fresher in Bengaluru"
    raw_job = {
        "job_id": "cached-credible-job",
        "job_title": "Junior Frontend Developer",
        "employer_name": "Example",
        "job_description": "JavaScript work.",
        "job_apply_link": "https://linkedin.example/jobs/1",
        "job_city": "Bengaluru",
        "job_location": "Bengaluru",
        "job_posted_at_datetime_utc": (datetime.now(UTC) - timedelta(days=1)).isoformat(),
        "job_publisher": "LinkedIn",
    }
    connection = job_db.connect_db()
    try:
        with connection:
            connection.execute(
                "INSERT INTO job_cache (cache_key, response_json, fetched_at) VALUES (?, ?, ?)",
                (
                    jobs._cache_key(query, "Bengaluru", "in", "fresher"),
                    json.dumps({"data": {"jobs": [raw_job], "cursor": None}}),
                    (datetime.now(UTC) - timedelta(days=2)).isoformat(),
                ),
            )
    finally:
        connection.close()
    monkeypatch.setattr(jobs, "_search", lambda *_args, **_kwargs: pytest.fail("source selection made a live request"))
    result = jobs.find_jobs(902, source_mode="credible", cache_only=True)

    assert result["cache_hits"] == 1
    assert result["source"] == "cache"
    assert result["sample_data"] is False
    assert result["jobs"][0]["external_id"] == "cached-credible-job"
    assert {"result_count", "target_min", "shortfall_reason", "sources_available", "requests_used"} <= result.keys()


def test_older_fallback_is_not_selected_by_default(monkeypatch: pytest.MonkeyPatch):
    from app.phase2 import jobs

    monkeypatch.setattr(jobs, "JOB_MIN_RESULTS", 3)
    monkeypatch.setattr(jobs, "JOB_FRESH_SLOTS", 1)
    monkeypatch.setattr(jobs, "JOB_RECENT_SLOTS", 1)
    monkeypatch.setattr(jobs, "JOB_MAX_TOTAL", 3)
    now = datetime.now(UTC)
    ranked = [
        {"external_id": "fresh-1", "title": "Fresh One", "company": "A", "search_role": "Frontend", "age_bucket": "Last 7 days"},
        {"external_id": "recent-1", "title": "Recent One", "company": "B", "search_role": "Backend", "age_bucket": "8 to 15 days"},
        {"external_id": "older-1", "title": "Older One", "company": "C", "search_role": "Data", "age_bucket": "Older (16 to 30 days)"},
    ]
    assert len(jobs._select_varied_jobs(ranked, include_older=False)) == 2
    assert len(jobs._select_varied_jobs(ranked, include_older=True)) == 3


def test_search_metadata_fields_exist_for_sample_and_low_profile_paths(job_db, monkeypatch: pytest.MonkeyPatch):
    from app.phase2 import jobs

    monkeypatch.delenv("JOB_DEMO_MODE", raising=False)
    monkeypatch.delenv("JSEARCH_API_KEY", raising=False)
    monkeypatch.setattr(jobs, "load_profile", lambda _user_id: {"skills": {}})
    monkeypatch.setattr(jobs, "get_job_preferences", lambda _user_id: None)
    required = {
        "result_count", "target_min", "shortfall_reason", "sources_available", "requests_used",
        "mode", "source_mode", "counts", "dropped", "raw_count", "switch_hint",
    }
    sample = jobs.find_jobs(903)
    assert required <= sample.keys()
    assert sample["sample_data"] is True

    monkeypatch.setenv("JSEARCH_API_KEY", "fixture-only-key")
    low_profile = jobs.find_jobs(903)
    assert required <= low_profile.keys()
    assert low_profile["sample_data"] is False
    assert low_profile["raw_count"] == low_profile["result_count"] + sum(low_profile["dropped"].values())


def test_jobs_find_route_ignores_publisher_filter_and_keeps_source_mode(two_students, monkeypatch: pytest.MonkeyPatch):
    from app.phase2 import routes

    monkeypatch.setattr(routes, "JOB_DEFAULT_SOURCE_MODE", "all")
    seen: dict[str, Any] = {}

    def fake_find(user_id, *, source_mode="all", cache_only=False):
        seen.update({"user_id": user_id, "source_mode": source_mode, "cache_only": cache_only})
        return {"jobs": [], "source": "cache", "sample_data": False}

    monkeypatch.setattr(routes, "find_jobs", fake_find)
    response = two_students["first"].post(
        "/phase2/jobs/find",
        json={"source": "LinkedIn", "cache_only": True},
    )
    assert response.status_code == 200, response.text
    assert seen == {
        "user_id": two_students["first_id"],
        "source_mode": "all",
        "cache_only": True,
    }
    credible_response = two_students["first"].post(
        "/phase2/jobs/find",
        json={"source": "LinkedIn", "source_mode": "credible", "cache_only": True},
    )
    assert credible_response.status_code == 200, credible_response.text
    assert seen["source_mode"] == "credible"


def _persist_sample_pool_job(jobs_module, role: str, *, publisher: str = "CampusBoard", description: str | None = None):
    sample = _sample_response()["data"]["jobs"][0]
    job = jobs_module._normalize_job(sample)
    assert job is not None
    text = description or "Build accessible frontend applications with JavaScript, React, HTML, and CSS."
    job.update({
        "external_id": "sample-pool-" + role.casefold().replace(" ", "-"),
        "title": "Junior Frontend Developer",
        "company": "Pool Test Company",
        "location": "Bengaluru, India",
        "description": text,
        "snippet": jobs_module._display_snippet(text),
        "url": "https://jobs.example.invalid/apply",
        "posted_at": (datetime.now(UTC) - timedelta(days=1)).isoformat(),
        "publisher": publisher,
        "employment_type": "FULLTIME",
        "apply_options": [],
        "sample_data": False,
    })
    jobs_module._persist_shared_jobs([job], role)
    return job


def _configure_frontend_pool_search(jobs_module, monkeypatch: pytest.MonkeyPatch):
    roles = [{"role": "Frontend Developer", "search_queries": ["frontend developer fresher"]}]
    monkeypatch.setattr(jobs_module, "load_role_templates", lambda: (60, roles))
    monkeypatch.setattr(
        jobs_module,
        "load_profile",
        lambda _user_id: {"skills": {
            "JavaScript": {"score": 78}, "React": {"score": 74},
            "HTML": {"score": 72}, "CSS": {"score": 70},
        }},
    )
    monkeypatch.setattr(
        jobs_module,
        "get_job_preferences",
        lambda _user_id: {"roles": ["Frontend Developer"], "keywords": "", "location": "Bengaluru", "level": "fresher"},
    )


def test_source_modes_reuse_one_saved_pool_and_return_both_counts(job_db, monkeypatch: pytest.MonkeyPatch):
    from app.phase2 import jobs

    monkeypatch.delenv("JOB_DEMO_MODE", raising=False)
    _configure_frontend_pool_search(jobs, monkeypatch)
    _persist_sample_pool_job(jobs, "Frontend Developer", publisher="CampusBoard")
    monkeypatch.setattr(jobs, "_search", lambda *_args, **_kwargs: pytest.fail("mode selection called JSearch"))

    all_sources = jobs.find_jobs(920, source_mode="all", cache_only=True)
    credible = jobs.find_jobs(920, source_mode="credible", cache_only=True)

    assert [job["external_id"] for job in all_sources["jobs"]] == ["sample-pool-frontend-developer"]
    assert all_sources["jobs"][0]["source_trust"] == "unverified"
    assert all_sources["jobs"][0]["from_saved_pool"] is True
    assert all_sources["counts"] == {"credible": 0, "all": 1}
    assert credible["jobs"] == []
    assert credible["counts"] == {"credible": 0, "all": 1}
    assert credible["switch_hint"] == "Switch to All sources to see 1 more"
    for result in (all_sources, credible):
        assert result["raw_count"] == result["result_count"] + sum(result["dropped"].values())
        assert result["sample_data"] is False


def test_job_from_earlier_search_is_served_from_shared_pool_without_provider_call(job_db, monkeypatch: pytest.MonkeyPatch):
    from app.phase2 import jobs

    monkeypatch.delenv("JOB_DEMO_MODE", raising=False)
    monkeypatch.setenv("JSEARCH_API_KEY", "fixture-only-key")
    _configure_frontend_pool_search(jobs, monkeypatch)
    monkeypatch.setattr(jobs, "JOB_MIN_RESULTS", 0)
    monkeypatch.setattr(jobs, "JOB_MAX_EXTRA_PAGES", 0)
    now = datetime.now(UTC)
    provider_calls: list[str] = []

    def fake_search(query, _country, **_kwargs):
        provider_calls.append(query)
        return {"data": {"jobs": [{
            "job_id": "earlier-live-search-job",
            "job_title": "Junior Frontend Developer",
            "employer_name": "Pool Company",
            "job_description": "Build frontend applications with JavaScript and React.",
            "job_apply_link": "https://linkedin.example/jobs/frontend",
            "job_city": "Bengaluru",
            "job_location": "Bengaluru",
            "job_posted_at_datetime_utc": (now - timedelta(days=1)).isoformat(),
            "job_publisher": "LinkedIn",
        }], "cursor": None}}

    monkeypatch.setattr(jobs, "_search", fake_search)
    first = jobs.find_jobs(924)
    assert [job["external_id"] for job in first["jobs"]] == ["earlier-live-search-job"]

    connection = job_db.connect_db()
    try:
        with connection:
            connection.execute(
                "DELETE FROM job_cache WHERE cache_key NOT LIKE ?",
                (jobs.JOB_POOL_PREFIX + "%",),
            )
    finally:
        connection.close()

    monkeypatch.setattr(jobs, "_search", lambda *_args, **_kwargs: pytest.fail("saved pool attempted a provider call"))
    later = jobs.find_jobs(924, cache_only=True)

    assert len(provider_calls) == 1
    assert [job["external_id"] for job in later["jobs"]] == ["earlier-live-search-job"]
    assert later["jobs"][0]["from_saved_pool"] is True
    assert later["source"] == "cache"
    assert later["sample_data"] is False


def test_fee_phrase_is_removed_in_both_source_modes(job_db, monkeypatch: pytest.MonkeyPatch):
    from app.phase2 import jobs

    monkeypatch.delenv("JOB_DEMO_MODE", raising=False)
    _configure_frontend_pool_search(jobs, monkeypatch)
    _persist_sample_pool_job(jobs, "Frontend Developer", publisher="LinkedIn", description="Please pay to apply for this role.")
    monkeypatch.setattr(jobs, "_search", lambda *_args, **_kwargs: pytest.fail("cache-only filter called JSearch"))

    for mode in ("credible", "all"):
        result = jobs.find_jobs(921, source_mode=mode, cache_only=True)
        assert result["jobs"] == []
        assert result["dropped"]["fee_phrase"] == 1
        assert result["raw_count"] == result["result_count"] + sum(result["dropped"].values())


def test_demo_snapshot_can_replay_both_modes_without_provider_calls(job_db, monkeypatch: pytest.MonkeyPatch, tmp_path: Path):
    from app.phase2 import jobs

    monkeypatch.setenv("JOB_DEMO_MODE", "1")
    _configure_frontend_pool_search(jobs, monkeypatch)
    monkeypatch.setattr(jobs, "DEMO_SNAPSHOT_PATH", tmp_path / "jobs.json")
    sample = _sample_response()["data"]["jobs"][0]
    now = datetime.now(UTC)
    sample_job = jobs._normalize_job(sample)
    assert sample_job is not None
    sample_job.update({
        "external_id": "demo-real-frontend",
        "title": "Junior Frontend Developer",
        "company": "Snapshot Company",
        "location": "Bengaluru",
        "description": "JavaScript and React frontend work.",
        "snippet": "JavaScript and React frontend work.",
        "posted_at": (now - timedelta(days=1)).isoformat(),
        "publisher": "CampusBoard",
        "role": "Frontend Developer",
        "provider": "jsearch",
    })
    jobs.DEMO_SNAPSHOT_PATH.write_text(
        json.dumps({"captured_at": now.isoformat(), "jobs": [sample_job]}),
        encoding="utf-8",
    )
    monkeypatch.setattr(jobs, "_search", lambda *_args, **_kwargs: pytest.fail("demo replay called JSearch"))

    all_sources = jobs.find_jobs(922, source_mode="all")
    credible = jobs.find_jobs(922, source_mode="credible")

    assert all_sources["source"] == credible["source"] == "snapshot"
    assert all_sources["jobs"][0]["external_id"] == "demo-real-frontend"
    assert all_sources["counts"] == credible["counts"] == {"credible": 0, "all": 1}
    assert credible["jobs"] == []
    assert all_sources["sample_data"] is credible["sample_data"] is False
    assert "snapshot reason: demo_mode" in all_sources["banner"]
    assert f"ages as of {now.date().isoformat()}" in all_sources["banner"]
    for result in (all_sources, credible):
        assert result["raw_count"] == result["result_count"] + sum(result["dropped"].values())


def test_fit_ties_prefer_credible_or_direct_sources_before_match_count(monkeypatch: pytest.MonkeyPatch):
    from app.phase2 import jobs

    now = datetime.now(UTC).isoformat()
    records = [
        {"external_id": "unverified", "source_trust": "unverified", "posted_at": now},
        {"external_id": "credible", "source_trust": "credible", "posted_at": now},
        {"external_id": "direct", "source_trust": "company_direct", "posted_at": now},
    ]
    monkeypatch.setattr(
        jobs,
        "rank_jobs",
        lambda values, _scores: [
            {**item, "fit": 80, "matched_skills": ["React"], "missing_skills": [], "group": "Top matches"}
            for item in values
        ],
    )

    ranked = jobs._ranked_per_role({"Frontend Developer": records}, {"React": 80}, 4)

    assert [job["external_id"] for job in ranked] == ["credible", "direct", "unverified"]


def test_two_pages_reserve_cost_factor_and_respect_per_click_budget(job_db, monkeypatch: pytest.MonkeyPatch):
    from app.phase2 import jobs

    monkeypatch.setattr(jobs, "JSEARCH_PAGE_COST_FACTOR", 2)
    monkeypatch.setattr(jobs, "JSEARCH_DAILY_CAP", 20)
    monkeypatch.setattr(jobs, "JSEARCH_MONTHLY_CAP", 20)
    reservation = jobs._reserve_api_call(units=2 * jobs.JSEARCH_PAGE_COST_FACTOR)
    assert reservation
    connection = job_db.connect_db()
    try:
        assert connection.execute("SELECT COUNT(*) FROM api_usage_reservations").fetchone()[0] == 4
    finally:
        connection.close()
    jobs._finish_api_call(reservation, sent=True)
    connection = job_db.connect_db()
    try:
        assert connection.execute("SELECT SUM(calls) FROM api_usage WHERE provider = ?", (jobs.PROVIDER,)).fetchone()[0] == 4
    finally:
        connection.close()

    monkeypatch.setattr(jobs, "_search", lambda *_args, **_kwargs: pytest.fail("per-click cap called JSearch"))
    live_count = [2]
    _records, error = jobs._fetch_query(
        "frontend developer fresher",
        [0],
        live_request_count=live_count,
        request_budget=3,
        max_pages=1,
    )
    assert "per-click" in str(error)
    assert live_count == [2]


def test_configured_pages_per_role_send_and_reserve_each_page(job_db, monkeypatch: pytest.MonkeyPatch):
    from app.phase2 import jobs

    monkeypatch.delenv("JOB_DEMO_MODE", raising=False)
    monkeypatch.setenv("JSEARCH_API_KEY", "fixture-only-key")
    monkeypatch.setattr(jobs, "JOB_PAGES_PER_ROLE", 2)
    monkeypatch.setattr(jobs, "JOB_MIN_RESULTS", 0)
    monkeypatch.setattr(jobs, "JOB_MAX_EXTRA_PAGES", 0)
    monkeypatch.setattr(jobs, "JOB_MAX_REQUESTS_PER_CLICK", 8)
    monkeypatch.setattr(jobs, "JSEARCH_PAGE_COST_FACTOR", 2)
    monkeypatch.setattr(jobs, "JSEARCH_DAILY_CAP", 8)
    monkeypatch.setattr(jobs, "JSEARCH_MONTHLY_CAP", 8)
    monkeypatch.setattr(jobs.time, "sleep", lambda *_args: None)
    roles = [
        {"role": "Frontend Developer", "search_queries": ["frontend developer fresher"]},
        {"role": "Backend Developer", "search_queries": ["backend developer fresher"]},
    ]
    monkeypatch.setattr(jobs, "load_role_templates", lambda: (60, roles))
    monkeypatch.setattr(
        jobs,
        "load_profile",
        lambda _user_id: {"skills": {name: {"score": 75} for name in ("JavaScript", "React", "Backend", "DBMS")}},
    )
    monkeypatch.setattr(
        jobs,
        "get_job_preferences",
        lambda _user_id: {
            "roles": [role["role"] for role in roles],
            "keywords": "",
            "location": "Bengaluru",
            "level": "fresher",
        },
    )
    requests: list[tuple[str, str | None]] = []

    def fake_search(query, country, *, cursor=None, **_kwargs):
        role_name = "Frontend Developer" if "frontend" in query.casefold() else "Backend Developer"
        page = 1 if cursor is None else 2
        requests.append((role_name, cursor))
        return {
            "data": {
                "jobs": [{
                    "job_id": f"{role_name}-{page}",
                    "job_title": f"Junior {role_name} {page}",
                    "employer_name": f"Example {role_name} {page}",
                    "job_description": "Build applications using JavaScript, React, Backend and DBMS.",
                    "job_apply_link": f"https://linkedin.example/jobs/{page}",
                    "job_city": "Bengaluru",
                    "job_location": "Bengaluru",
                    "job_posted_at_datetime_utc": (datetime.now(UTC) - timedelta(days=1)).isoformat(),
                    "job_publisher": "LinkedIn",
                }],
                "cursor": f"{role_name}-cursor-2" if page == 1 else None,
            }
        }

    monkeypatch.setattr(jobs, "_search", fake_search)

    result = jobs.find_jobs(923)

    assert len(requests) == 4
    assert {role: sum(request_role == role for request_role, _cursor in requests) for role in (item["role"] for item in roles)} == {
        "Frontend Developer": 2,
        "Backend Developer": 2,
    }
    assert [cursor for _role, cursor in requests] == [None, "Frontend Developer-cursor-2", None, "Backend Developer-cursor-2"]
    assert result["requests_used"] == 8
    connection = job_db.connect_db()
    try:
        used = connection.execute(
            "SELECT COALESCE(SUM(calls), 0) FROM api_usage WHERE provider = ?",
            (jobs.PROVIDER,),
        ).fetchone()[0]
    finally:
        connection.close()
    assert used == 8
    assert result["sample_data"] is False


def test_age_filter_rejects_jobs_older_than_the_30_day_pool_window():
    from app.phase2 import jobs

    now = datetime.now(UTC)
    job = {"posted_at": (now - timedelta(days=31)).isoformat()}
    assert jobs._with_age_bucket(job, now, include_older=True) is None


def test_pool_results_exclude_jobs_older_than_30_days(job_db, monkeypatch: pytest.MonkeyPatch):
    from app.phase2 import jobs

    monkeypatch.delenv("JOB_DEMO_MODE", raising=False)
    _configure_frontend_pool_search(jobs, monkeypatch)
    old_job = _persist_sample_pool_job(jobs, "Frontend Developer")
    old_job["posted_at"] = (datetime.now(UTC) - timedelta(days=31)).isoformat()
    jobs._persist_shared_jobs([old_job], "Frontend Developer")
    monkeypatch.setattr(jobs, "_search", lambda *_args, **_kwargs: pytest.fail("pool replay called JSearch"))

    result = jobs.find_jobs(925, cache_only=True)

    assert result["jobs"] == []
    assert result["dropped"]["age"] == 1
    assert result["sample_data"] is False
    assert result["raw_count"] == result["result_count"] + sum(result["dropped"].values())


def test_check_jsearch_pages_requests_two_pages_and_prints_no_provider_text(monkeypatch: pytest.MonkeyPatch, capsys):
    from scripts import check_jsearch_pages

    monkeypatch.setenv("JSEARCH_API_KEY", "fixture-only-key")
    monkeypatch.setattr(check_jsearch_pages, "JSEARCH_PAGE_COST_FACTOR", 2)
    reserved: list[int] = []
    finished: list[tuple[str, bool]] = []
    monkeypatch.setattr(check_jsearch_pages, "_reserve_api_call", lambda *, units: reserved.append(units) or "reservation")
    monkeypatch.setattr(check_jsearch_pages, "_finish_api_call", lambda reservation, *, sent: finished.append((reservation, sent)))
    request_details: dict[str, Any] = {}

    class Response:
        status_code = 200

        def raise_for_status(self):
            return None

        def json(self):
            return {"data": {"jobs": [{"job_title": "not printed"}, {"job_title": "also not printed"}]}}

    def fake_get(url, *, headers, params, timeout):
        request_details.update({"url": url, "headers": headers, "params": params, "timeout": timeout})
        return Response()

    monkeypatch.setattr(check_jsearch_pages.httpx, "get", fake_get)

    exit_code = check_jsearch_pages.main()

    assert exit_code == 0
    assert reserved == [4]
    assert finished == [("reservation", True)]
    assert request_details["params"]["num_pages"] == 2
    assert request_details["params"]["country"] == "in"
    assert request_details["timeout"] == 60
    output = capsys.readouterr().out
    assert "HTTP status: 200" in output and "Result count: 2" in output
    assert "Reminder: Compare your provider dashboard before and after: +2 means 1 unit per page, +4 means doubled" in output
    assert len(output.strip().splitlines()) == 3
    assert "fixture-only-key" not in output and "not printed" not in output
