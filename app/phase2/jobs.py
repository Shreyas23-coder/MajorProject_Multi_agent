"""Adzuna search with local cache, daily request cap, and deterministic scoring."""

from __future__ import annotations

import hashlib
import json
import time
from datetime import UTC, date, datetime, timedelta
from typing import Any

import httpx

from app.config import (
    ADZUNA_APP_ID,
    ADZUNA_APP_KEY,
    ADZUNA_DAILY_CAP,
    JOB_CACHE_HOURS,
)
from app.db import connect_db
from app.phase2.matcher import rank_jobs
from app.phase2.profile import load_profile
from app.phase2.roles import rank_roles, skill_score

COUNTRY = "in"
API_ROOT = "https://api.adzuna.com/v1/api"
PROVIDER = "adzuna"


def _cache_key(query: str) -> str:
    value = f"{COUNTRY}|{query.casefold()}|{date.today().isoformat()}"
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def _cached(connection: Any, cache_key: str) -> tuple[list[dict[str, Any]] | None, bool]:
    row = connection.execute(
        "SELECT response_json, fetched_at FROM job_cache WHERE cache_key = ?",
        (cache_key,),
    ).fetchone()
    if not row:
        return None, False
    fetched = datetime.fromisoformat(row["fetched_at"].replace("Z", "+00:00"))
    if fetched.tzinfo is None:
        fetched = fetched.replace(tzinfo=UTC)
    records = json.loads(row["response_json"])
    fresh = datetime.now(UTC) - fetched < timedelta(hours=JOB_CACHE_HOURS)
    return records, fresh


def _reserve_api_call() -> bool:
    today = date.today().isoformat()
    connection = connect_db()
    try:
        connection.execute("BEGIN IMMEDIATE")
        row = connection.execute(
            "SELECT calls FROM api_usage WHERE day = ? AND provider = ?",
            (today, PROVIDER),
        ).fetchone()
        calls = int(row["calls"]) if row else 0
        if calls >= ADZUNA_DAILY_CAP:
            connection.rollback()
            return False
        connection.execute(
            """
            INSERT INTO api_usage (day, provider, calls) VALUES (?, ?, 1)
            ON CONFLICT(day, provider) DO UPDATE SET calls = calls + 1
            """,
            (today, PROVIDER),
        )
        connection.commit()
        return True
    finally:
        connection.close()


def _search(query: str) -> list[dict[str, Any]]:
    if not ADZUNA_APP_ID or not ADZUNA_APP_KEY:
        raise RuntimeError("Adzuna credentials are not configured in the local .env file.")
    response = httpx.get(
        f"{API_ROOT}/jobs/{COUNTRY}/search/1",
        params={
            "app_id": ADZUNA_APP_ID,
            "app_key": ADZUNA_APP_KEY,
            "results_per_page": 20,
            "what": query,
            "max_days_old": 60,
            "sort_by": "date",
            "content-type": "application/json",
        },
        timeout=15,
    )
    response.raise_for_status()
    payload = response.json()
    results = payload.get("results") if isinstance(payload, dict) else None
    if not isinstance(results, list):
        raise RuntimeError("Adzuna returned a response without a results list.")

    jobs = []
    for item in results:
        if not isinstance(item, dict) or item.get("id") is None:
            continue
        company = item.get("company") or {}
        location = item.get("location") or {}
        jobs.append(
            {
                "source": PROVIDER,
                "external_id": str(item["id"]),
                "title": str(item.get("title") or ""),
                "company": str(company.get("display_name") or ""),
                "location": str(location.get("display_name") or ""),
                "snippet": str(item.get("description") or "")[:500],
                "url": str(item.get("redirect_url") or ""),
                "posted_at": str(item.get("created") or ""),
            }
        )
    return jobs


def _fetch_query(query: str, cache_hit_count: list[int]) -> tuple[list[dict[str, Any]], str | None]:
    cache_key = _cache_key(query)
    connection = connect_db()
    try:
        cached, fresh = _cached(connection, cache_key)
    finally:
        connection.close()
    if fresh and cached is not None:
        cache_hit_count[0] += 1
        return cached, None

    try:
        if not _reserve_api_call():
            raise RuntimeError("The configured Adzuna daily request cap has been reached.")
        records = _search(query)
        now = datetime.now(UTC).isoformat()
        connection = connect_db()
        try:
            with connection:
                connection.execute(
                    """
                    INSERT INTO job_cache (cache_key, response_json, fetched_at)
                    VALUES (?, ?, ?)
                    ON CONFLICT(cache_key) DO UPDATE SET
                        response_json=excluded.response_json, fetched_at=excluded.fetched_at
                    """,
                    (cache_key, json.dumps(records, ensure_ascii=False), now),
                )
                connection.executemany(
                    """
                    INSERT INTO jobs (
                        source, external_id, title, company, location, snippet, url,
                        posted_at, fetched_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                    ON CONFLICT(source, external_id) DO UPDATE SET
                        title=excluded.title, company=excluded.company, location=excluded.location,
                        snippet=excluded.snippet, url=excluded.url, posted_at=excluded.posted_at,
                        fetched_at=excluded.fetched_at
                    """,
                    [
                        (
                            PROVIDER,
                            job["external_id"],
                            job["title"],
                            job["company"],
                            job["location"],
                            job["snippet"],
                            job["url"],
                            job["posted_at"],
                            now,
                        )
                        for job in records
                    ],
                )
        finally:
            connection.close()
        time.sleep(0.4)
        return records, None
    except (httpx.HTTPError, RuntimeError, ValueError) as exc:
        if cached is not None:
            cache_hit_count[0] += 1
            return cached, str(exc)
        return [], str(exc)


def find_jobs(user_id: int) -> dict[str, Any]:
    """Use the top profile-fit roles to search, cache, and rank Adzuna jobs."""
    profile = load_profile(user_id)
    scores = profile.get("skills", {})
    available_skills = sum(skill_score(value) is not None for value in scores.values())
    if available_skills < 4:
        return {
            "jobs": [],
            "banner": "Take assessments in at least four skills before searching for role matches.",
            "cache_hits": 0,
        }

    roles = [role for role in rank_roles(scores) if role["eligible"]][:3]
    queries = []
    for role in roles:
        for query in role.get("search_queries", []):
            if query not in queries:
                queries.append(query)

    cache_hit_count = [0]
    all_jobs: dict[str, dict[str, Any]] = {}
    errors: list[str] = []
    for query in queries:
        records, error = _fetch_query(query, cache_hit_count)
        if error:
            errors.append(error)
        for job in records:
            all_jobs[job["external_id"]] = job

    ranked = rank_jobs(list(all_jobs.values()), scores)
    connection = connect_db()
    try:
        now = datetime.now(UTC).isoformat()
        with connection:
            for job in ranked:
                row = connection.execute(
                    "SELECT id FROM jobs WHERE source = ? AND external_id = ?",
                    (PROVIDER, job["external_id"]),
                ).fetchone()
                if not row:
                    continue
                connection.execute(
                    """
                    INSERT INTO match_results
                        (user_id, job_id, fit, matched_json, missing_json, grp, computed_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                    ON CONFLICT(user_id, job_id) DO UPDATE SET
                        fit=excluded.fit, matched_json=excluded.matched_json,
                        missing_json=excluded.missing_json, grp=excluded.grp,
                        computed_at=excluded.computed_at
                    """,
                    (
                        user_id,
                        row["id"],
                        job["fit"],
                        json.dumps(job["matched_skills"]),
                        json.dumps(job["missing_skills"]),
                        job["group"],
                        now,
                    ),
                )
    finally:
        connection.close()

    banner = None
    if errors:
        banner = "Some live searches were unavailable; showing fresh or cached results where available. Use Paste a Job Description for direct analysis."
    return {
        "jobs": ranked[:10],
        "banner": banner,
        "cache_hits": cache_hit_count[0],
        "attribution": "Jobs by Adzuna",
    }
