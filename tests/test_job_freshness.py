"""Freshness, selection, cache, and cursor-pagination tests using local fixtures."""

from __future__ import annotations

import json
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from typing import Any

import pytest


def _sample_payload() -> dict[str, Any]:
    sample_path = Path(__file__).resolve().parents[1] / "Docs" / "jsearch_sample_response.json"
    return json.loads(sample_path.read_text(encoding="utf-8"))


def _raw_job(index: int, posted_at: datetime, title: str = "Junior Frontend Developer") -> dict[str, Any]:
    rows = _sample_payload()["data"]["jobs"]
    raw = dict(rows[index % len(rows)])
    raw["job_id"] = f"freshness-{index}-{raw['job_id']}"
    raw["job_title"] = title
    raw["job_description"] = "Python JavaScript React entry-level role from the checked sample fixture."
    raw["job_posted_at_datetime_utc"] = posted_at.isoformat()
    raw["job_employment_type"] = "FULLTIME"
    return raw


def _normalized(index: int, posted_at: datetime, title: str = "Junior Frontend Developer") -> dict[str, Any]:
    from app.phase2 import jobs

    result = jobs._normalize_job(_raw_job(index, posted_at, title))
    assert result is not None
    return result


@pytest.fixture
def freshness_db(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    from app import db as database

    database_path = (tmp_path / "freshness-test.sqlite3").resolve()
    project_database = (Path(__file__).resolve().parents[1] / "app.db").resolve()
    assert database_path != project_database
    monkeypatch.setattr(database, "DB_PATH", database_path)
    database.init_db()
    return database


def test_sample_jobs_are_bucketed_and_expire_against_current_time(monkeypatch: pytest.MonkeyPatch):
    from app.phase2 import jobs

    now = datetime(2026, 10, 24, 12, 0, tzinfo=UTC)
    monkeypatch.setattr(jobs, "JOB_FRESH_DAYS", 7)
    monkeypatch.setattr(jobs, "JOB_MAX_AGE_DAYS", 15)

    fresh = jobs._with_age_bucket(_normalized(0, now - timedelta(days=7)), now)
    recent = jobs._with_age_bucket(_normalized(1, now - timedelta(days=7, seconds=1)), now)
    oldest = jobs._with_age_bucket(_normalized(2, now - timedelta(days=15)), now)
    expired = jobs._with_age_bucket(_normalized(3, now - timedelta(days=15, seconds=1)), now)

    assert fresh is not None and fresh["age_bucket"] == "Last 7 days"
    assert recent is not None and recent["age_bucket"] == "8 to 15 days"
    assert oldest is not None and oldest["age_bucket"] == "8 to 15 days"
    assert expired is None


def test_selection_interleaves_roles_and_applies_company_cap(monkeypatch: pytest.MonkeyPatch):
    from app.phase2 import jobs

    monkeypatch.setattr(jobs, "JOB_FRESH_DAYS", 7)
    monkeypatch.setattr(jobs, "JOB_MAX_AGE_DAYS", 15)
    monkeypatch.setattr(jobs, "JOB_FRESH_SLOTS", 3)
    monkeypatch.setattr(jobs, "JOB_RECENT_SLOTS", 3)
    monkeypatch.setattr(jobs, "JOB_MAX_TOTAL", 10)
    monkeypatch.setattr(jobs, "JOB_MAX_PER_COMPANY", 1)

    def candidate(external_id: str, role: str, company: str, fit: int, bucket: str) -> dict[str, Any]:
        return {
            "external_id": external_id,
            "title": f"{external_id} Developer",
            "company": company,
            "fit": fit,
            "search_role": role,
            "age_bucket": bucket,
            "posted_at": "2026-10-24T12:00:00+00:00",
        }

    ranked = [
        candidate("f1", "Role A", "Shared Co", 98, "Last 7 days"),
        candidate("f2", "Role A", "Shared Co", 96, "Last 7 days"),
        candidate("f3", "Role B", "Fresh B", 94, "Last 7 days"),
        candidate("f4", "Role C", "Fresh C", 92, "Last 7 days"),
        candidate("r1", "Role A", "Recent A", 90, "8 to 15 days"),
        candidate("r2", "Role B", "Recent B", 88, "8 to 15 days"),
        candidate("r3", "Role C", "Recent C", 86, "8 to 15 days"),
    ]

    selected = jobs._select_varied_jobs(ranked)

    assert [job["external_id"] for job in selected] == ["f1", "f3", "f4", "r1", "r2", "r3"]
    assert [job["search_role"] for job in selected] == ["Role A", "Role B", "Role C", "Role A", "Role B", "Role C"]
    assert len({job["company"] for job in selected}) == len(selected)


def test_selection_fills_short_fresh_bucket_from_recent_bucket(monkeypatch: pytest.MonkeyPatch):
    from app.phase2 import jobs

    monkeypatch.setattr(jobs, "JOB_FRESH_DAYS", 7)
    monkeypatch.setattr(jobs, "JOB_MAX_AGE_DAYS", 15)
    monkeypatch.setattr(jobs, "JOB_FRESH_SLOTS", 2)
    monkeypatch.setattr(jobs, "JOB_RECENT_SLOTS", 2)
    monkeypatch.setattr(jobs, "JOB_MAX_TOTAL", 10)
    monkeypatch.setattr(jobs, "JOB_MAX_PER_COMPANY", 2)
    candidates = [
        {"external_id": "fresh-1", "title": "Fresh One", "company": "A", "fit": 90, "search_role": "A", "age_bucket": "Last 7 days"},
        {"external_id": "recent-1", "title": "Recent One", "company": "B", "fit": 88, "search_role": "A", "age_bucket": "8 to 15 days"},
        {"external_id": "recent-2", "title": "Recent Two", "company": "C", "fit": 87, "search_role": "B", "age_bucket": "8 to 15 days"},
        {"external_id": "recent-3", "title": "Recent Three", "company": "D", "fit": 86, "search_role": "C", "age_bucket": "8 to 15 days"},
    ]

    selected = jobs._select_varied_jobs(candidates)

    assert [job["external_id"] for job in selected] == ["fresh-1", "recent-1", "recent-2", "recent-3"]


def test_cache_key_covers_provider_query_location_country_level_date_page_day_and_cursor(monkeypatch: pytest.MonkeyPatch):
    from app.phase2 import jobs

    base = {
        "query": "frontend developer",
        "location": "Bengaluru",
        "country": "in",
        "level": "fresher",
        "date_posted": "month",
        "page": 1,
        "day": "2026-10-24",
        "cursor": "cursor-one",
    }
    original = jobs._cache_key(**base)
    assert jobs._cache_key(**base) == original
    for field, value in (
        ("query", "backend developer"),
        ("location", "Mysuru"),
        ("country", "us"),
        ("level", "internship"),
        ("date_posted", "week"),
        ("page", 2),
        ("day", "2026-10-25"),
        ("cursor", "cursor-two"),
    ):
        variant = {**base, field: value}
        assert jobs._cache_key(**variant) != original
    monkeypatch.setattr(jobs, "PROVIDER", "another-provider")
    assert jobs._cache_key(**base) != original


def test_cached_raw_response_is_reaged_and_second_page_uses_cursor_and_quota(
    freshness_db,
    monkeypatch: pytest.MonkeyPatch,
):
    from app.phase2 import jobs

    monkeypatch.setattr(jobs, "JOB_FRESH_SLOTS", 3)
    monkeypatch.setattr(jobs, "JOB_RECENT_SLOTS", 2)
    monkeypatch.setattr(jobs, "JOB_FRESH_DAYS", 7)
    monkeypatch.setattr(jobs, "JOB_MAX_AGE_DAYS", 15)
    now = datetime.now(UTC)
    page_one_jobs = [_raw_job(index, now - timedelta(days=2)) for index in range(2)]
    page_two_jobs = [_raw_job(index + 2, now - timedelta(days=3)) for index in range(3)]
    calls: list[dict[str, Any]] = []
    reservations: list[str] = []
    finishes: list[tuple[str, bool]] = []

    def reserve():
        token = f"reservation-{len(reservations) + 1}"
        reservations.append(token)
        return token

    def search(_query: str, _country: str, **kwargs: Any):
        calls.append(dict(kwargs))
        jobs_page = page_one_jobs if len(calls) == 1 else page_two_jobs
        cursor = "page-two-cursor" if len(calls) == 1 else None
        return {"data": {"jobs": jobs_page, "cursor": cursor}}

    monkeypatch.setattr(jobs, "_reserve_api_call", reserve)
    monkeypatch.setattr(jobs, "_finish_api_call", lambda reservation, *, sent: finishes.append((reservation, sent)))
    monkeypatch.setattr(jobs, "_search", search)
    monkeypatch.setattr(jobs, "JOB_MAX_AGE_DAYS", 15)

    results, error = jobs._fetch_query(
        "frontend fresher",
        [0],
        location="Bengaluru",
        level="fresher",
        now=now,
    )

    assert error is None
    assert len(results) == 5
    assert len(calls) == 2
    assert calls[0]["date_posted"] == calls[1]["date_posted"] == "month"
    assert calls[0]["cursor"] is None
    assert calls[1]["cursor"] == "page-two-cursor"
    assert all(call["raw_response"] is True for call in calls)
    assert reservations == ["reservation-1", "reservation-2"]
    assert finishes == [("reservation-1", True), ("reservation-2", True)]

    day = date.today().isoformat()
    cache_key = jobs._cache_key("frontend fresher", "Bengaluru", "in", "fresher", "month", 1, day)
    connection = freshness_db.connect_db()
    try:
        stored = connection.execute(
            "SELECT response_json FROM job_cache WHERE cache_key = ?",
            (cache_key,),
        ).fetchone()
        assert stored is not None
        assert isinstance(json.loads(stored["response_json"]), dict)
    finally:
        connection.close()

    future_reference = now + timedelta(days=6)
    cached_results, cached_error = jobs._fetch_query(
        "frontend fresher",
        [0],
        location="Bengaluru",
        level="fresher",
        now=future_reference,
    )
    assert cached_error is None
    assert len(calls) == 2
    assert cached_results[0]["age_bucket"] == "8 to 15 days"


def test_second_page_is_not_sent_when_mocked_quota_is_exhausted(
    freshness_db,
    monkeypatch: pytest.MonkeyPatch,
):
    from app.phase2 import jobs

    monkeypatch.setattr(jobs, "JOB_FRESH_SLOTS", 3)
    monkeypatch.setattr(jobs, "JOB_RECENT_SLOTS", 2)
    monkeypatch.setattr(jobs, "JOB_FRESH_DAYS", 7)
    monkeypatch.setattr(jobs, "JOB_MAX_AGE_DAYS", 15)
    now = datetime.now(UTC)
    calls: list[dict[str, Any]] = []
    reservations: list[str | None] = []

    def reserve():
        value = "first-reservation" if not reservations else None
        reservations.append(value)
        return value

    def search(_query: str, _country: str, **kwargs: Any):
        calls.append(dict(kwargs))
        return {"data": {"jobs": [_raw_job(0, now - timedelta(days=1))], "cursor": "next"}}

    monkeypatch.setattr(jobs, "_reserve_api_call", reserve)
    monkeypatch.setattr(jobs, "_finish_api_call", lambda *_args, **_kwargs: None)
    monkeypatch.setattr(jobs, "_search", search)

    results, error = jobs._fetch_query("quota query", [0], now=now)

    assert len(results) == 1
    assert error and "cap reached" in error
    assert len(calls) == 1
    assert reservations == ["first-reservation", None]


def test_second_page_is_skipped_when_first_page_meets_the_slot_target(
    freshness_db,
    monkeypatch: pytest.MonkeyPatch,
):
    from app.phase2 import jobs

    monkeypatch.setattr(jobs, "JOB_FRESH_SLOTS", 2)
    monkeypatch.setattr(jobs, "JOB_RECENT_SLOTS", 2)
    monkeypatch.setattr(jobs, "JOB_FRESH_DAYS", 7)
    monkeypatch.setattr(jobs, "JOB_MAX_AGE_DAYS", 15)
    now = datetime.now(UTC)
    calls: list[dict[str, Any]] = []

    def search(_query: str, _country: str, **kwargs: Any):
        calls.append(dict(kwargs))
        return {
            "data": {
                "jobs": [_raw_job(index, now - timedelta(days=1)) for index in range(4)],
                "cursor": "unused-next-page",
            }
        }

    monkeypatch.setattr(jobs, "_reserve_api_call", lambda: "reservation")
    monkeypatch.setattr(jobs, "_finish_api_call", lambda *_args, **_kwargs: None)
    monkeypatch.setattr(jobs, "_search", search)

    results, error = jobs._fetch_query("enough results", [0], now=now)

    assert error is None
    assert len(results) == 4
    assert len(calls) == 1


@pytest.mark.parametrize(
    "reason",
    ["demo_mode", "no_key", "provider_error", "cap_reached", "no_results"],
)
def test_snapshot_response_carries_reason_and_capture_date(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    reason: str,
):
    from app.phase2 import jobs

    capture_date = "2026-10-24"
    capture_time = "2026-10-24T12:00:00+00:00"
    snapshot = {
        "captured_at": capture_time,
        "jobs": [
            {
                **_normalized(0, datetime(2026, 10, 23, 12, 0, tzinfo=UTC), "Junior Backend Developer"),
                "provider": "jsearch",
                "sample_data": False,
                "captured_at": capture_time,
            }
        ],
    }
    snapshot_path = tmp_path / "snapshot.json"
    snapshot_path.write_text(json.dumps(snapshot), encoding="utf-8")
    monkeypatch.setattr(jobs, "DEMO_SNAPSHOT_PATH", snapshot_path)

    result = jobs._demo_snapshot_result(
        {},
        0,
        level="fresher",
        selected_roles=["Backend Developer"],
        snapshot_reason=reason,
    )

    assert result["source"] == "snapshot"
    assert result["snapshot_reason"] == reason
    assert result["capture_date"] == capture_date
    assert reason in result["banner"]
    assert capture_date in result["banner"]
    assert result["jobs"] and result["jobs"][0]["posted_days_ago"] == 1
