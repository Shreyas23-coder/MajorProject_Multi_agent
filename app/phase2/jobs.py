"""JSearch job discovery, shared response cache, and per-user skill scoring."""

from __future__ import annotations

import hashlib
import html
import json
import math
import os
import re
import secrets
import time
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from typing import Any, Mapping
from urllib.parse import urlsplit

import httpx
import yaml

from app.config import (
    ADZUNA_APP_ID,
    ADZUNA_APP_KEY,
    ADZUNA_DAILY_CAP,
    JOB_CACHE_HOURS,
    JOB_FRESH_DAYS,
    JOB_FRESH_SLOTS,
    JSEARCH_API_ROOT,
    JSEARCH_COUNTRY,
    JSEARCH_DAILY_CAP,
    JSEARCH_MONTHLY_CAP,
    JOB_MAX_AGE_DAYS,
    JOB_MAX_PER_COMPANY,
    JOB_MAX_RESULTS,
    JOB_MAX_TOTAL,
    JOB_MIN_RESULTS,
    JOB_MAX_EXTRA_PAGES,
    JOB_MAX_REQUESTS_PER_CLICK,
    JOB_ALLOW_OLDER_FALLBACK,
    JOB_RECENT_SLOTS,
    JOB_DEFAULT_SOURCE_MODE,
    JOB_PAGES_PER_ROLE,
    JSEARCH_PAGE_COST_FACTOR,
    PROJECT_ROOT,
    get_jsearch_api_key,
)
from app.db import connect_db, ensure_api_usage_reservations_schema, ensure_job_preferences_schema
from app.phase2.matcher import rank_jobs, recognize_role
from app.phase2.profile import load_profile
from app.phase2.roles import load_role_templates, rank_roles, skill_score

PROVIDER = "jsearch"
JSEARCH_DATE_POSTED = "month"
REQUEST_TIMEOUT_SECONDS = 35
RESERVATION_TTL_MINUTES = 10
DEMO_SNAPSHOT_PATH = Path(__file__).resolve().parents[2] / "Data" / "demo" / "jobs_snapshot.json"
JOB_SOURCES_PATH = PROJECT_ROOT / "Data" / "Config" / "job_sources.yaml"
JOB_POOL_PREFIX = "pool-job:"
MAX_JOB_SNAPSHOT_AGE_DAYS = 30
SAMPLE_JOBS = [
    {
        "source": "sample",
        "sample_data": True,
        "external_id": "demo-sw-01",
        "title": "Graduate Software Engineer",
        "company": "Demo employer (sample)",
        "location": "Bengaluru (sample)",
        "snippet": "Sample role mentioning DSA, Python coding, databases, and software fundamentals.",
        "url": "",
        "posted_at": "",
        "publisher": "VTU Compass sample",
    },
    {
        "source": "sample",
        "sample_data": True,
        "external_id": "demo-backend-01",
        "title": "Junior Backend Developer",
        "company": "Demo employer (sample)",
        "location": "Mysuru (sample)",
        "snippet": "Sample role mentioning REST APIs, backend development, SQL, and databases.",
        "url": "",
        "posted_at": "",
        "publisher": "VTU Compass sample",
    },
    {
        "source": "sample",
        "sample_data": True,
        "external_id": "demo-frontend-01",
        "title": "Associate Frontend Developer",
        "company": "Demo employer (sample)",
        "location": "Remote · India (sample)",
        "snippet": "Sample role mentioning JavaScript, React, accessibility, and frontend development.",
        "url": "",
        "posted_at": "",
        "publisher": "VTU Compass sample",
    },
    {
        "source": "sample",
        "sample_data": True,
        "external_id": "demo-cloud-01",
        "title": "Cloud / DevOps Intern",
        "company": "Demo employer (sample)",
        "location": "Bengaluru (sample)",
        "snippet": "Sample role mentioning cloud basics, Linux, networking, and automation.",
        "url": "",
        "posted_at": "",
        "publisher": "VTU Compass sample",
    },
]


def _compact(value: str) -> str:
    return " ".join(str(value or "").split())


def get_job_preferences(user_id: int) -> dict[str, Any] | None:
    """Return only the preferences belonging to the supplied session user."""
    connection = connect_db()
    try:
        ensure_job_preferences_schema(connection)
        row = connection.execute(
            "SELECT roles_json, keywords, location, level FROM job_preferences WHERE user_id = ?",
            (user_id,),
        ).fetchone()
        if not row:
            return None
        try:
            roles = json.loads(row["roles_json"])
        except (TypeError, json.JSONDecodeError):
            roles = []
        if not isinstance(roles, list):
            roles = []
        return {
            "roles": [str(role) for role in roles[:3] if isinstance(role, str)],
            "keywords": str(row["keywords"] or ""),
            "location": str(row["location"] or ""),
            "level": row["level"] if row["level"] in ("internship", "fresher") else "fresher",
        }
    finally:
        connection.close()


def _cache_key(
    query: str,
    location: str = "",
    country: str = JSEARCH_COUNTRY,
    level: str = "fresher",
    date_posted: str = JSEARCH_DATE_POSTED,
    page: int | str = 1,
    day: str | None = None,
    cursor: str | None = None,
) -> str:
    cursor_hash = hashlib.sha256(str(cursor or "").encode("utf-8")).hexdigest() if cursor else ""
    normalized = "|".join(
        (
            PROVIDER,
            _compact(query).casefold(),
            _compact(location).casefold(),
            _compact(country).casefold(),
            _compact(level).casefold(),
            _compact(date_posted).casefold(),
            str(page),
            day or date.today().isoformat(),
            cursor_hash,
        )
    )
    return hashlib.sha256(normalized.encode("utf-8")).hexdigest()


def _cached(connection: Any, cache_key: str) -> tuple[Any | None, bool]:
    row = connection.execute(
        "SELECT response_json, fetched_at FROM job_cache WHERE cache_key = ?",
        (cache_key,),
    ).fetchone()
    if not row:
        return None, False
    try:
        response = json.loads(row["response_json"])
        if not (
            isinstance(response, dict)
            or (isinstance(response, list) and all(isinstance(record, dict) for record in response))
        ):
            return None, False
        fetched = datetime.fromisoformat(row["fetched_at"].replace("Z", "+00:00"))
    except (TypeError, ValueError, json.JSONDecodeError):
        return None, False
    if fetched.tzinfo is None:
        fetched = fetched.replace(tzinfo=UTC)
    fresh = datetime.now(UTC) - fetched < timedelta(hours=JOB_CACHE_HOURS)
    return response, fresh


class JSearchQuotaExceeded(RuntimeError):
    """Raised when no JSearch quota remains for the current period."""


def _reserve_api_call(
    *,
    daily_cap: int | None = None,
    monthly_cap: int | None = None,
    units: int = 1,
) -> str | None:
    """Atomically reserve provider billing units; only sent units enter api_usage."""
    units = max(1, int(units))
    daily_limit = JSEARCH_DAILY_CAP if daily_cap is None else daily_cap
    monthly_limit = JSEARCH_MONTHLY_CAP if monthly_cap is None else monthly_cap
    today = date.today()
    day_text = today.isoformat()
    month_start = today.replace(day=1).isoformat()
    now = datetime.now(UTC)
    stale_before = (now - timedelta(minutes=RESERVATION_TTL_MINUTES)).isoformat()
    reservation_id = secrets.token_hex(18)
    connection = connect_db()
    try:
        ensure_api_usage_reservations_schema(connection)
        connection.execute("BEGIN IMMEDIATE")
        connection.execute(
            "DELETE FROM api_usage_reservations WHERE reserved_at < ?",
            (stale_before,),
        )
        daily_row = connection.execute(
            "SELECT calls FROM api_usage WHERE day = ? AND provider = ?",
            (day_text, PROVIDER),
        ).fetchone()
        monthly_row = connection.execute(
            "SELECT COALESCE(SUM(calls), 0) AS calls FROM api_usage WHERE day >= ? AND day <= ? AND provider = ?",
            (month_start, day_text, PROVIDER),
        ).fetchone()
        pending_daily = connection.execute(
            "SELECT COUNT(*) AS calls FROM api_usage_reservations WHERE day = ? AND provider = ?",
            (day_text, PROVIDER),
        ).fetchone()
        pending_monthly = connection.execute(
            "SELECT COUNT(*) AS calls FROM api_usage_reservations WHERE day >= ? AND day <= ? AND provider = ?",
            (month_start, day_text, PROVIDER),
        ).fetchone()
        daily_calls = int(daily_row["calls"]) if daily_row else 0
        monthly_calls = int(monthly_row["calls"] or 0)
        daily_pending = int(pending_daily["calls"] or 0)
        monthly_pending = int(pending_monthly["calls"] or 0)
        if daily_calls + daily_pending + units > daily_limit or monthly_calls + monthly_pending + units > monthly_limit:
            connection.rollback()
            return None
        connection.executemany(
            """INSERT INTO api_usage_reservations
               (reservation_id, day, provider, reserved_at) VALUES (?, ?, ?, ?)""",
            [
                (f"{reservation_id}:{index}", day_text, PROVIDER, now.isoformat())
                for index in range(units)
            ],
        )
        connection.commit()
        return reservation_id
    finally:
        connection.close()


def _finish_api_call(reservation_id: str, *, sent: bool) -> None:
    """Release an unsent reservation or convert a sent request into usage."""
    connection = connect_db()
    try:
        connection.execute("BEGIN IMMEDIATE")
        reservations = connection.execute(
            "SELECT day, provider FROM api_usage_reservations WHERE reservation_id = ? OR reservation_id LIKE ?",
            (reservation_id, reservation_id + ":%"),
        ).fetchall()
        if reservations and sent:
            reservation = reservations[0]
            units = len(reservations)
            connection.execute(
                """INSERT INTO api_usage (day, provider, calls) VALUES (?, ?, ?)
                   ON CONFLICT(day, provider) DO UPDATE SET calls = calls + excluded.calls""",
                (reservation["day"], reservation["provider"], units),
            )
        connection.execute(
            "DELETE FROM api_usage_reservations WHERE reservation_id = ? OR reservation_id LIKE ?",
            (reservation_id, reservation_id + ":%"),
        )
        connection.commit()
    finally:
        connection.close()


def _request_was_sent(error: Exception) -> bool:
    """Count response errors and post-connect timeouts, not failed connects."""
    if getattr(error, "response", None) is not None:
        return True
    if isinstance(error, httpx.TimeoutException):
        return not isinstance(error, (httpx.ConnectTimeout, httpx.PoolTimeout))
    if isinstance(error, (httpx.ReadError, httpx.WriteError, httpx.RemoteProtocolError, ValueError)):
        return True
    return False


def _clean_text(value: Any, limit: int) -> str:
    """Strip markup/control characters and bound provider-supplied text."""
    if value is None or isinstance(value, (dict, list, tuple, bool)):
        return ""
    text = html.unescape(str(value))
    text = re.sub(r"<(script|style)\b[^>]*>.*?</\1\s*>", " ", text, flags=re.IGNORECASE | re.DOTALL)
    text = re.sub(r"<[^>]*>", " ", text)
    text = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]", " ", text)
    return _compact(text)[:limit]


def _display_snippet(description: str, limit: int = 400) -> str:
    """Return a short display excerpt ending at a word boundary when possible."""
    if len(description) <= limit:
        return description
    excerpt = description[:limit]
    boundary = excerpt.rfind(" ")
    return excerpt[:boundary] if boundary > 0 else ""


def _clean_url(value: Any) -> str:
    candidate = _clean_text(value, 2048)
    try:
        parsed = urlsplit(candidate)
    except ValueError:
        return ""
    if parsed.scheme.casefold() not in {"http", "https"} or not parsed.hostname:
        return ""
    if parsed.username or parsed.password:
        return ""
    return candidate


def _clean_apply_options(value: Any) -> list[dict[str, Any]]:
    if not isinstance(value, list):
        return []
    options: list[dict[str, Any]] = []
    for item in value[:20]:
        if not isinstance(item, Mapping):
            continue
        publisher = _clean_text(item.get("publisher"), 120)
        apply_link = _clean_url(item.get("apply_link"))
        is_direct = item.get("is_direct") is True
        if publisher or apply_link:
            options.append({"publisher": publisher, "apply_link": apply_link, "is_direct": is_direct})
    return options


def _job_source_config() -> dict[str, Any]:
    try:
        payload = yaml.safe_load(JOB_SOURCES_PATH.read_text(encoding="utf-8")) or {}
    except (OSError, yaml.YAMLError):
        payload = {}
    if not isinstance(payload, dict):
        payload = {}
    sources = payload.get("sources")
    if not isinstance(sources, list):
        sources = []
    payload["sources"] = [
        item for item in sources
        if isinstance(item, dict) and str(item.get("name") or "").strip()
    ]
    return payload


def _matched_source_names(job: Mapping[str, Any], source_config: Mapping[str, Any] | None = None) -> list[str]:
    config = source_config or _job_source_config()
    source_texts = [str(job.get("publisher") or "").casefold()]
    options = job.get("apply_options")
    if isinstance(options, list):
        source_texts.extend(
            str(option.get("publisher") or "").casefold()
            for option in options
            if isinstance(option, Mapping)
        )
    matched: list[str] = []
    for item in config.get("sources", []):
        if not isinstance(item, Mapping):
            continue
        name = str(item.get("name") or "").strip()
        aliases = item.get("aliases") if isinstance(item.get("aliases"), list) else []
        aliases = [str(alias).strip().casefold() for alias in aliases if str(alias).strip()]
        direct_match = bool(item.get("direct_only")) and any(
            isinstance(option, Mapping) and option.get("is_direct") is True
            for option in options or []
        )
        if direct_match or any(alias in text for alias in aliases for text in source_texts):
            matched.append(name)
    return matched


def _filter_by_mode(
    jobs: list[dict[str, Any]],
    source_config: Mapping[str, Any] | None = None,
    source_mode: str = "credible",
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    config = source_config or _job_source_config()
    mode = str(source_mode or "credible").casefold()
    counts: dict[str, set[str]] = {}
    credible_count_names: set[str] = set()
    matched_jobs: list[dict[str, Any]] = []
    for job in jobs:
        options = job.get("apply_options")
        credible_names = _matched_source_names(job, config)
        direct = any(
            isinstance(option, Mapping) and option.get("is_direct") is True
            for option in (options if isinstance(options, list) else [])
        )
        publisher_values = [job.get("publisher")]
        if isinstance(options, list):
            publisher_values.extend(
                option.get("publisher") for option in options if isinstance(option, Mapping)
            )
        publisher_names: list[str] = []
        for value in publisher_values:
            name = _clean_text(value, 120)
            if name and name.casefold() not in {item.casefold() for item in publisher_names}:
                publisher_names.append(name)
        if direct and "Company site" not in publisher_names:
            publisher_names.append("Company site")
        has_credible_board = any(name.casefold() != "company site" for name in credible_names)
        trust = "company_direct" if direct else "credible" if has_credible_board else "unverified"
        all_source_names = list(dict.fromkeys([*credible_names, *publisher_names]))
        credible_count_names.update(name.casefold() for name in credible_names)
        if direct:
            credible_count_names.add("company site")
        external_id = str(job.get("external_id") or "")
        for name in all_source_names:
            counts.setdefault(name, set()).add(external_id or str(id(job)))
        mode_ok = mode == "all" or trust in {"credible", "company_direct"}
        if not mode_ok:
            continue
        copy = {
            **job,
            "matched_sources": all_source_names,
            "credible_sources": credible_names,
            "source_trust": trust,
            "direct_employer": direct,
        }
        if credible_names and not _matched_source_names({"publisher": job.get("publisher")}, config):
            copy["verified_source"] = credible_names[0]
        copy.pop("apply_options", None)
        matched_jobs.append(copy)
    available = [
        {"name": name, "count": len(ids), "credible": name.casefold() in credible_count_names}
        for name, ids in counts.items()
        if ids
    ]
    return matched_jobs, available


def _pool_cache_key(external_id: str) -> str:
    digest = hashlib.sha256(str(external_id).encode("utf-8")).hexdigest()
    return JOB_POOL_PREFIX + digest


def _persist_shared_jobs(jobs: list[dict[str, Any]], role_tag: str | None = None) -> None:
    """Persist fetched JSearch rows in existing jobs/job_cache tables, without schema changes."""
    if not jobs:
        return
    connection = connect_db()
    fetched_at = datetime.now(UTC).isoformat()
    try:
        with connection:
            for job in jobs:
                external_id = str(job.get("external_id") or "")
                if not external_id or job.get("sample_data"):
                    continue
                cache_key = _pool_cache_key(external_id)
                existing = connection.execute(
                    "SELECT response_json FROM job_cache WHERE cache_key = ?",
                    (cache_key,),
                ).fetchone()
                existing_payload: dict[str, Any] = {}
                if existing:
                    try:
                        parsed = json.loads(existing["response_json"])
                        if isinstance(parsed, dict):
                            existing_payload = parsed
                    except (TypeError, ValueError, json.JSONDecodeError):
                        pass
                role_tags = existing_payload.get("role_tags", [])
                if not isinstance(role_tags, list):
                    role_tags = []
                role_tags = [str(value) for value in role_tags if str(value).strip()]
                if role_tag and role_tag not in role_tags:
                    role_tags.append(role_tag)
                previous_job = existing_payload.get("job")
                pooled_job = {**(previous_job if isinstance(previous_job, dict) else {}), **job}
                payload = {"_pool_entry": True, "role_tags": role_tags, "job": pooled_job}
                connection.execute(
                    """INSERT INTO job_cache (cache_key, response_json, fetched_at) VALUES (?, ?, ?)
                       ON CONFLICT(cache_key) DO UPDATE SET
                           response_json=excluded.response_json, fetched_at=excluded.fetched_at""",
                    (cache_key, json.dumps(payload, ensure_ascii=False), fetched_at),
                )
                connection.execute(
                    """INSERT INTO jobs
                       (source, external_id, title, company, location, snippet, url, posted_at,
                        role_guess, skill_hits_json, fetched_at)
                       VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, NULL, ?)
                       ON CONFLICT(source, external_id) DO UPDATE SET
                           title=excluded.title, company=excluded.company, location=excluded.location,
                           snippet=excluded.snippet, url=excluded.url, posted_at=excluded.posted_at,
                           role_guess=excluded.role_guess, fetched_at=excluded.fetched_at""",
                    (
                        PROVIDER,
                        external_id,
                        str(job.get("title") or ""),
                        str(job.get("company") or ""),
                        str(job.get("location") or ""),
                        str(job.get("description") or job.get("snippet") or ""),
                        str(job.get("url") or ""),
                        str(job.get("posted_at") or ""),
                        role_tags[0] if role_tags else None,
                        fetched_at,
                    ),
                )
    finally:
        connection.close()


def _read_shared_job_pool() -> list[dict[str, Any]]:
    connection = connect_db()
    try:
        rows = connection.execute(
            "SELECT source, external_id, title, company, location, snippet, url, posted_at, role_guess, fetched_at "
            "FROM jobs WHERE source = ? ORDER BY fetched_at DESC",
            (PROVIDER,),
        ).fetchall()
        pooled: list[dict[str, Any]] = []
        for row in rows:
            external_id = str(row["external_id"] or "")
            if not external_id:
                continue
            metadata_row = connection.execute(
                "SELECT response_json FROM job_cache WHERE cache_key = ?",
                (_pool_cache_key(external_id),),
            ).fetchone()
            metadata: dict[str, Any] = {}
            if metadata_row:
                try:
                    parsed = json.loads(metadata_row["response_json"])
                    if isinstance(parsed, dict) and parsed.get("_pool_entry") is True:
                        metadata = parsed
                except (TypeError, ValueError, json.JSONDecodeError):
                    pass
            job_data = metadata.get("job") if isinstance(metadata.get("job"), dict) else {}
            job = {
                "source": PROVIDER,
                "external_id": external_id,
                "title": str(job_data.get("title") or row["title"] or ""),
                "company": str(job_data.get("company") or row["company"] or ""),
                "location": str(job_data.get("location") or row["location"] or ""),
                "description": str(job_data.get("description") or row["snippet"] or ""),
                "snippet": str(job_data.get("snippet") or _display_snippet(job_data.get("description") or row["snippet"] or "")),
                "url": str(job_data.get("url") or row["url"] or ""),
                "posted_at": str(job_data.get("posted_at") or row["posted_at"] or ""),
                "publisher": str(job_data.get("publisher") or ""),
                "apply_options": _clean_apply_options(job_data.get("apply_options")),
                "employment_type": str(job_data.get("employment_type") or ""),
                "highlights": job_data.get("highlights"),
                "role_tags": metadata.get("role_tags", []) if isinstance(metadata.get("role_tags"), list) else [],
                "from_saved_pool": True,
                "sample_data": False,
            }
            if not job["role_tags"] and row["role_guess"]:
                job["role_tags"] = [str(row["role_guess"])]
            pooled.append(job)
        return pooled
    finally:
        connection.close()


def _pool_candidates(
    selected_roles: list[str],
    location: str,
    role_templates: list[Mapping[str, Any]],
    request_ids: set[str],
) -> list[dict[str, Any]]:
    selected = set(selected_roles)
    candidates: list[dict[str, Any]] = []
    for job in _read_shared_job_pool():
        title = str(job.get("title") or "")
        tags = [str(tag) for tag in job.get("role_tags", []) if str(tag).strip()]
        inferred = recognize_role(title, role_templates)
        inferred_name = str(inferred["role"]) if inferred else ""
        applicable = [tag for tag in tags if tag in selected]
        if not applicable and not tags and inferred_name in selected:
            applicable = [inferred_name]
        if not applicable:
            continue
        job_location = _compact(job.get("location") or "").casefold()
        wanted_location = _compact(location).casefold()
        if wanted_location and wanted_location not in job_location:
            continue
        search_role = inferred_name if inferred_name in applicable else applicable[0]
        external_id = str(job.get("external_id") or "")
        if external_id and external_id in request_ids:
            continue
        candidates.append({
            **job,
            "role_tags": tags or applicable,
            "search_role": search_role,
            "from_saved_pool": external_id not in request_ids,
        })
    return candidates


def _hide_phrase_matches(job: Mapping[str, Any], source_config: Mapping[str, Any] | None = None) -> bool:
    phrases = (source_config or _job_source_config()).get("hide_phrases", [])
    text = str(job.get("description") or job.get("snippet") or "").casefold()
    return any(str(phrase).strip().casefold() in text for phrase in phrases if str(phrase).strip())


def _has_trust_warning(job: Mapping[str, Any], source_config: Mapping[str, Any] | None = None) -> bool:
    config = source_config or _job_source_config()
    blocked = config.get("unsafe_link_hosts", [])
    urls = [str(job.get("url") or "")]
    options = job.get("apply_options")
    if isinstance(options, list):
        urls.extend(str(option.get("apply_link") or "") for option in options if isinstance(option, Mapping))
    description = str(job.get("description") or job.get("snippet") or "").casefold()
    for blocked_value in blocked if isinstance(blocked, list) else []:
        entry = str(blocked_value).strip().casefold()
        if not entry:
            continue
        if entry in description:
            return True
        blocked_host, _, blocked_path = entry.partition("/")
        for raw_url in urls:
            try:
                parsed = urlsplit(raw_url)
                host = (parsed.hostname or "").casefold().removeprefix("www.")
            except ValueError:
                continue
            if host and (host == blocked_host or host.endswith("." + blocked_host)):
                if not blocked_path or parsed.path.casefold().startswith("/" + blocked_path):
                    return True
    return False


def _prepare_job_for_search(
    job: Mapping[str, Any],
    now: datetime,
    level: str,
    *,
    include_older: bool = JOB_ALLOW_OLDER_FALLBACK,
    source_config: Mapping[str, Any] | None = None,
    age_drop_count: list[int] | None = None,
) -> dict[str, Any] | None:
    if _job_cleaning_drop_reason(job, now, level, source_config=source_config) is not None:
        return None
    aged = _with_age_bucket(job, now, include_older=True)
    if aged is None:
        if age_drop_count is not None:
            age_drop_count[0] += 1
        return None
    warning = _has_trust_warning(aged, source_config)
    return {**aged, "trust_warning": warning}


def _job_cleaning_drop_reason(
    job: Mapping[str, Any],
    now: datetime,
    level: str,
    *,
    source_config: Mapping[str, Any] | None = None,
) -> str | None:
    if bool(job.get("sample_data")) or str(job.get("source") or job.get("provider") or PROVIDER).casefold() == "sample":
        return "sample"
    if _hide_phrase_matches(job, source_config):
        return "fee_phrase"
    title = str(job.get("title") or "")
    if level == "fresher" and re.search(r"\b(senior|lead|manager|principal|director)\b", title, re.I):
        return "seniority"
    if level in {"fresher", "internship"}:
        description = str(job.get("description") or job.get("snippet") or "")[:800]
        if _requires_three_years(title, title=True) or _requires_three_years(description):
            return "years"
    employment = str(job.get("employment_type") or "").casefold()
    if level == "internship" and employment and "intern" not in employment:
        return "other"
    if _with_age_bucket(job, now, include_older=True) is None:
        return "age"
    return None


def _monthly_requests_remaining() -> int:
    connection = None
    try:
        connection = connect_db()
        ensure_api_usage_reservations_schema(connection)
        month_start = date.today().replace(day=1).isoformat()
        today = date.today().isoformat()
        row = connection.execute(
            "SELECT COALESCE(SUM(calls), 0) AS calls FROM api_usage WHERE day >= ? AND day <= ? AND provider = ?",
            (month_start, today, PROVIDER),
        ).fetchone()
        reserved = connection.execute(
            "SELECT COUNT(*) AS calls FROM api_usage_reservations WHERE day >= ? AND day <= ? AND provider = ?",
            (month_start, today, PROVIDER),
        ).fetchone()
        used = int(row["calls"] or 0) + int(reserved["calls"] or 0)
        return max(0, JSEARCH_MONTHLY_CAP - used)
    except Exception:
        return 0
    finally:
        if connection is not None:
            connection.close()


def _clean_number(value: Any) -> int | float | None:
    if value is None or isinstance(value, bool):
        return None
    try:
        number = float(value)
    except (TypeError, ValueError, OverflowError):
        return None
    if not math.isfinite(number) or number < 0:
        return None
    return int(number) if number.is_integer() else number


def _clean_highlights(value: Any, depth: int = 0) -> Any:
    if depth > 3:
        return None
    if isinstance(value, Mapping):
        cleaned: dict[str, Any] = {}
        for key, item in list(value.items())[:12]:
            clean_key = _clean_text(key, 80)
            if clean_key:
                cleaned[clean_key] = _clean_highlights(item, depth + 1)
        return cleaned
    if isinstance(value, list):
        return [_clean_highlights(item, depth + 1) for item in value[:12]]
    if isinstance(value, str):
        return _clean_text(value, 500)
    if isinstance(value, float) and not math.isfinite(value):
        return None
    if isinstance(value, (int, float, bool)) or value is None:
        return value
    return None


def _normalize_job(item: Mapping[str, Any]) -> dict[str, Any] | None:
    """Map only fields present in the checked JSearch response fixture."""
    job_id = _clean_text(item.get("job_id"), 1000)
    if not job_id:
        return None
    city = _clean_text(item.get("job_city"), 160)
    location = _clean_text(item.get("job_location") or city, 200)
    highlights = item.get("job_highlights")
    description = _clean_text(item.get("job_description"), 8000)
    return {
        "source": PROVIDER,
        "external_id": job_id,
        "title": _clean_text(item.get("job_title"), 240),
        "company": _clean_text(item.get("employer_name"), 200),
        "description": description,
        "snippet": _display_snippet(description),
        "url": _clean_url(item.get("job_apply_link")),
        "city": city,
        "location": location,
        "posted_at": _clean_text(item.get("job_posted_at_datetime_utc"), 80),
        "publisher": _clean_text(item.get("job_publisher"), 120),
        "apply_options": _clean_apply_options(item.get("apply_options")),
        "employment_type": _clean_text(item.get("job_employment_type"), 80),
        "is_remote": item.get("job_is_remote") if isinstance(item.get("job_is_remote"), bool) else None,
        "min_salary": _clean_number(item.get("job_min_salary")),
        "max_salary": _clean_number(item.get("job_max_salary")),
        "highlights": _clean_highlights(highlights) if isinstance(highlights, (dict, list)) else None,
    }


def _search(
    query: str,
    country: str = JSEARCH_COUNTRY,
    *,
    allow_demo: bool = False,
    date_posted: str = JSEARCH_DATE_POSTED,
    level: str = "all",
    cursor: str | None = None,
    raw_response: bool = False,
) -> Any:
    if job_demo_mode_enabled() and not allow_demo:
        raise RuntimeError("JSearch is disabled in demo mode.")
    key = get_jsearch_api_key()
    if not key:
        raise RuntimeError("JSearch is not configured.")
    params: dict[str, Any] = {
        "query": query,
        "country": country,
        "num_pages": 1,
        "date_posted": date_posted,
    }
    if level == "fresher":
        params["job_requirements"] = "under_3_years_experience"
    elif level == "internship":
        params["employment_types"] = "INTERN"
    if cursor:
        params["cursor"] = cursor
    response = httpx.get(
        f"{JSEARCH_API_ROOT}/search-v2",
        headers={"x-api-key": key},
        params=params,
        timeout=REQUEST_TIMEOUT_SECONDS,
    )
    response.raise_for_status()
    payload = response.json()
    if raw_response:
        if not isinstance(payload, dict) or not isinstance(payload.get("data"), dict):
            raise ValueError("JSearch returned an unexpected response shape.")
        return payload
    data = payload.get("data") if isinstance(payload, dict) else None
    records = data.get("jobs") if isinstance(data, dict) else None
    if not isinstance(records, list):
        raise ValueError("JSearch returned an unexpected response shape.")
    normalized = []
    for item in records:
        if isinstance(item, dict):
            job = _normalize_job(item)
            if job:
                normalized.append(job)
    return normalized


def _build_query(role: Mapping[str, Any], keywords: str = "", location: str = "", level: str = "fresher") -> str:
    """Build one provider query for a role and the student's saved filters."""
    candidates = [str(item) for item in role.get("search_queries", []) if str(item).strip()]
    if level == "internship":
        base = next((item for item in candidates if re.search(r"\bintern(ship)?\b", item, re.I)), "")
    else:
        base = next((item for item in candidates if re.search(r"\bfresher\b", item, re.I)), "")
    if not base:
        base = candidates[0] if candidates else str(role.get("role") or "")
    pieces = [_compact(base)]
    keyword_text = _compact(keywords)
    if keyword_text and keyword_text.casefold() not in base.casefold():
        pieces.append(keyword_text)
    query = _compact(" ".join(pieces))
    entry_wording = "internship" if level == "internship" else "fresher"
    if not re.search(r"\b(fresher|entry[- ]level|intern(ship)?)\b", query, re.I):
        query = _compact(f"{query} {entry_wording}")
    location_text = _compact(location)
    if location_text and location_text.casefold() not in query.casefold():
        query = f"{query} in {location_text}".strip()
    return query


def _fetch_query(
    query: str,
    cache_hit_count: list[int],
    *,
    location: str = "",
    country: str = JSEARCH_COUNTRY,
    level: str = "fresher",
    date_posted: str = JSEARCH_DATE_POSTED,
    live_request_count: list[int] | None = None,
    live_success_count: list[int] | None = None,
    now: datetime | None = None,
    max_pages: int = 2,
    start_page: int = 1,
    start_cursor: str | None = None,
    cache_only: bool = False,
    request_budget: int | None = None,
    return_state: bool = False,
    age_drop_count: list[int] | None = None,
    preserve_raw: bool = False,
) -> tuple[list[dict[str, Any]], str | None] | tuple[list[dict[str, Any]], str | None, str | None]:
    reference_now = now or datetime.now(UTC)
    request_count = live_request_count if live_request_count is not None else [0]
    success_count = live_success_count if live_success_count is not None else [0]
    results: list[dict[str, Any]] = []
    errors: list[str] = []
    cursor = start_cursor
    latest_cursor: str | None = None
    required = max(0, JOB_FRESH_SLOTS + JOB_RECENT_SLOTS)
    source_config = _job_source_config()
    request_units = max(1, int(JSEARCH_PAGE_COST_FACTOR))

    for offset in range(max(0, max_pages)):
        page_number = start_page + offset
        page_key = _cache_key(
            query,
            location,
            country,
            level,
            date_posted,
            page_number,
            cursor=cursor,
        )
        connection = connect_db()
        try:
            cached, cache_is_fresh = _cached(connection, page_key)
        finally:
            connection.close()

        response_payload: Any | None = None
        error: str | None = None
        if cache_only:
            if cached is not None:
                cache_hit_count[0] += 1
                response_payload = cached
        elif cache_is_fresh and cached is not None:
            cache_hit_count[0] += 1
            response_payload = cached
        else:
            over_click_budget = request_budget is not None and request_count[0] + request_units > request_budget
            reservation_id = (
                None
                if over_click_budget
                else _reserve_api_call(units=request_units)
            )
            if reservation_id is None:
                error = (
                    "JSearch per-click request budget reached. Showing cached or sample listings instead."
                    if over_click_budget
                    else "JSearch daily or monthly request cap reached. Showing cached or sample listings instead."
                )
            else:
                try:
                    response_payload = _search(
                        query,
                        country,
                        date_posted=date_posted,
                        level=level,
                        cursor=cursor,
                        raw_response=True,
                    )
                except Exception as exc:
                    _finish_api_call(reservation_id, sent=_request_was_sent(exc))
                    if _request_was_sent(exc):
                        request_count[0] += request_units
                    if isinstance(exc, httpx.TimeoutException):
                        error = "JSearch took too long to respond. Showing cached or sample listings instead."
                    elif isinstance(exc, httpx.HTTPStatusError):
                        error = f"JSearch returned HTTP {exc.response.status_code}. Showing cached or sample listings instead."
                    elif isinstance(exc, RuntimeError) and "cap" in str(exc).casefold():
                        error = "JSearch daily or monthly request cap reached. Showing cached or sample listings instead."
                    else:
                        error = "JSearch is unavailable. Showing cached or sample listings instead."
                else:
                    _finish_api_call(reservation_id, sent=True)
                    request_count[0] += request_units
                    success_count[0] += 1
                    if not isinstance(response_payload, dict):
                        response_payload = {"data": {"jobs": response_payload if isinstance(response_payload, list) else [], "cursor": None}}
                    fetched_at = datetime.now(UTC).isoformat()
                    connection = connect_db()
                    try:
                        with connection:
                            connection.execute(
                                """INSERT INTO job_cache (cache_key, response_json, fetched_at)
                                   VALUES (?, ?, ?)
                                   ON CONFLICT(cache_key) DO UPDATE SET
                                   response_json=excluded.response_json, fetched_at=excluded.fetched_at""",
                                (page_key, json.dumps(response_payload, ensure_ascii=False), fetched_at),
                            )
                            normalized_records, _page_cursor = _response_jobs(response_payload)
                            connection.executemany(
                                """INSERT INTO jobs (
                                       source, external_id, title, company, location, snippet, url,
                                       posted_at, fetched_at
                                   ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                                   ON CONFLICT(source, external_id) DO UPDATE SET
                                       title=excluded.title, company=excluded.company,
                                       location=excluded.location, snippet=excluded.snippet,
                                       url=excluded.url, posted_at=excluded.posted_at,
                                       fetched_at=excluded.fetched_at""",
                                [
                                    (
                                        PROVIDER,
                                        job.get("external_id", ""),
                                        job.get("title", ""),
                                        job.get("company", ""),
                                        job.get("location", ""),
                                        job.get("snippet", ""),
                                        job.get("url", ""),
                                        job.get("posted_at", ""),
                                        fetched_at,
                                    )
                                    for job in normalized_records
                                    if job.get("external_id")
                                ],
                            )
                    finally:
                        connection.close()

            if response_payload is None and cached is not None:
                cache_hit_count[0] += 1
                response_payload = cached

        if error:
            errors.append(error)
        if response_payload is None:
            break

        page_records, next_cursor = _response_jobs(response_payload)
        cleaned_page: list[dict[str, Any]] = []
        page_ids: set[str] = set()
        for job in page_records:
            candidate = dict(job) if preserve_raw else _prepare_job_for_search(
                job,
                reference_now,
                level,
                include_older=True,
                source_config=source_config,
                age_drop_count=age_drop_count,
            )
            external_id = str(candidate.get("external_id") or "") if candidate is not None else ""
            if candidate is not None and external_id and external_id not in page_ids:
                page_ids.add(external_id)
                cleaned_page.append(candidate)
        results.extend(cleaned_page)

        latest_cursor = next_cursor
        if offset + 1 < max_pages and len(results) < required and next_cursor:
            cursor = next_cursor
            continue
        break

    unique: dict[str, dict[str, Any]] = {}
    for job in results:
        unique.setdefault(str(job.get("external_id") or ""), job)
    records = list(unique.values())
    if return_state:
        return records, errors[0] if errors else None, latest_cursor
    return records, errors[0] if errors else None


def _response_jobs(response: Any) -> tuple[list[dict[str, Any]], str | None]:
    """Read either a raw JSearch envelope or a legacy normalized cache list."""
    if isinstance(response, list):
        source_records = response
        cursor = None
    elif isinstance(response, dict):
        data = response.get("data")
        source_records = data.get("jobs") if isinstance(data, dict) else None
        cursor_value = data.get("cursor") if isinstance(data, dict) else None
        cursor = _clean_text(cursor_value, 4000) or None
    else:
        return [], None
    if not isinstance(source_records, list):
        return [], cursor

    records: list[dict[str, Any]] = []
    for item in source_records:
        if not isinstance(item, dict):
            continue
        if item.get("external_id"):
            record = dict(item)
        else:
            record = _normalize_job(item)
        if record:
            records.append(record)
    return records, cursor


def _with_age_bucket(
    job: Mapping[str, Any],
    now: datetime,
    *,
    include_older: bool = False,
) -> dict[str, Any] | None:
    """Attach freshness metadata or reject an invalid, future, or expired posting."""
    posted_text = str(job.get("posted_at") or "").replace("Z", "+00:00")
    try:
        posted_at = datetime.fromisoformat(posted_text)
    except (TypeError, ValueError):
        return None
    if posted_at.tzinfo is None:
        posted_at = posted_at.replace(tzinfo=UTC)
    reference = now if now.tzinfo else now.replace(tzinfo=UTC)
    age_days = (reference - posted_at).total_seconds() / 86400
    maximum_age = MAX_JOB_SNAPSHOT_AGE_DAYS if include_older else JOB_MAX_AGE_DAYS
    if age_days < 0 or age_days > maximum_age:
        return None
    if age_days <= JOB_FRESH_DAYS:
        bucket = f"Last {JOB_FRESH_DAYS} days"
    elif age_days <= JOB_MAX_AGE_DAYS:
        bucket = f"8 to {JOB_MAX_AGE_DAYS} days"
    else:
        bucket = f"Older (16 to {MAX_JOB_SNAPSHOT_AGE_DAYS} days)"
    return {**dict(job), "age_bucket": bucket, "posted_days_ago": math.ceil(age_days)}


def _unscored(jobs: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [
        {
            **job,
            "fit": None,
            "role_guess": "Not scored",
            "group": "Unscored",
            "matched_skills": [],
            "missing_skills": [],
        }
        for job in jobs
    ]


DROP_REASONS = (
    "age", "seniority", "years", "duplicate", "sample", "fee_phrase",
    "company_cap", "source_filter", "other",
)


def _empty_drops() -> dict[str, int]:
    return {reason: 0 for reason in DROP_REASONS}


def _add_search_metadata(
    result: dict[str, Any],
    jobs: list[Mapping[str, Any]],
    *,
    sources_available: list[dict[str, Any]] | None = None,
    all_credible_count: int | None = None,
    requests_used: int = 0,
    shortfall_reason: str | None = None,
    source_mode: str | None = None,
    counts: Mapping[str, Any] | None = None,
    dropped: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    result_count = len(jobs)
    source_names = {
        str(name)
        for job in jobs
        for name in (job.get("matched_sources") or [])
        if str(name)
    }
    result.update({
        "result_count": result_count,
        "target_min": max(0, JOB_MIN_RESULTS),
        "shortfall_reason": shortfall_reason if result_count < max(0, JOB_MIN_RESULTS) else None,
        "sources_available": sources_available or [],
        "all_credible_count": max(0, len(jobs) if all_credible_count is None else int(all_credible_count)),
        "source_count": len(source_names),
        "requests_used": max(0, int(requests_used)),
        "requests_left_month": _monthly_requests_remaining(),
    })
    normalized_counts = dict(counts or result.get("counts") or {})
    normalized_counts["credible"] = max(0, int(normalized_counts.get("credible", result.get("all_credible_count", 0)) or 0))
    normalized_counts["all"] = max(0, int(normalized_counts.get("all", result_count) or 0))
    normalized_drops = _empty_drops()
    provided_drops = dropped or result.get("dropped") or {}
    for reason in DROP_REASONS:
        try:
            normalized_drops[reason] = max(0, int(provided_drops.get(reason, 0) or 0))
        except (TypeError, ValueError):
            normalized_drops[reason] = 0
    mode = (source_mode or result.get("source_mode") or JOB_DEFAULT_SOURCE_MODE).casefold()
    mode = mode if mode in {"credible", "all"} else "all"
    result["source_mode"] = mode
    result["mode"] = mode
    result["counts"] = normalized_counts
    result["dropped"] = normalized_drops
    result["raw_count"] = result_count + sum(normalized_drops.values())
    if not result.get("switch_hint"):
        extra = normalized_counts["all"] - normalized_counts["credible"]
        result["switch_hint"] = (
            f"Switch to All sources to see {extra} more"
            if mode == "credible" and extra > 0
            else None
        )
    if result_count < max(0, JOB_MIN_RESULTS) and result["shortfall_reason"] is None:
        result["shortfall_reason"] = "market"
    return result


def _sample_result(
    scores: Mapping[str, Any],
    available_skills: int,
    *,
    searched_for: str | None = None,
    snapshot_reason: str = "no_key",
    capture_date: str = "date unavailable",
    source_mode: str = JOB_DEFAULT_SOURCE_MODE,
    cache_hits: int = 0,
    requests_used: int = 0,
) -> dict[str, Any]:
    ranked = rank_jobs(SAMPLE_JOBS, scores) if available_skills >= 4 else []
    sample_candidates = [{**job, "sample_data": True} for job in ranked[:10]] if ranked else _unscored(SAMPLE_JOBS)
    jobs = sample_candidates if source_mode == "all" else []
    if available_skills < 4:
        detail = " Take assessments in at least four skills to see profile fit."
    else:
        detail = ""
    for job in jobs:
        job.setdefault("age_bucket", f"Last {JOB_FRESH_DAYS} days")
        job.setdefault("posted_days_ago", None)
    if jobs:
        banner = (
            f"SAMPLE DATA · Demonstration listings, not live vacancies. "
            f"Snapshot reason: {snapshot_reason}; capture date: {capture_date}.{detail}"
        )
    else:
        banner = f"No saved listings for this source mode. Snapshot reason: {snapshot_reason}; capture date: {capture_date}."
    result: dict[str, Any] = {
        "jobs": jobs,
        "banner": banner,
        "cache_hits": max(0, int(cache_hits)),
        "attribution": "Jobs via JSearch",
        "sample_data": bool(jobs),
        "source": "snapshot",
        "source_mode": source_mode,
        "snapshot_reason": snapshot_reason,
        "capture_date": capture_date,
        "age_groups": [
            {"label": f"Last {JOB_FRESH_DAYS} days", "count": len(jobs)},
            {"label": f"8 to {JOB_MAX_AGE_DAYS} days", "count": 0},
        ],
    }
    if searched_for:
        result["searched_for"] = searched_for
    return _add_search_metadata(
        result,
        jobs,
        sources_available=[],
        all_credible_count=0,
        requests_used=requests_used,
        source_mode=source_mode,
        counts={"credible": 0, "all": 0},
        dropped={**_empty_drops(), "sample": len(sample_candidates) if not jobs else 0},
        shortfall_reason=(
            "request_budget" if snapshot_reason in {"cap_reached", "provider_error"}
            else "market"
        ),
    )


def _ranked_per_role(
    role_records: Mapping[str, list[dict[str, Any]]],
    scores: Mapping[str, Any],
    available_skills: int,
) -> list[dict[str, Any]]:
    ranked: list[dict[str, Any]] = []
    for role_name, records in role_records.items():
        if available_skills >= 4:
            role_jobs = rank_jobs(records, scores)
        else:
            role_jobs = _unscored(records)
        role_jobs.sort(
            key=lambda job: (
                float(job.get("fit") or 0),
                1 if job.get("source_trust") in {"credible", "company_direct"} else 0,
                len(job.get("matched_skills") or []),
                _posted_timestamp(job),
            ),
            reverse=True,
        )
        for job in role_jobs[:max(0, JOB_MAX_RESULTS)]:
            ranked.append({**job, "search_role": role_name})
    return ranked


def _posted_timestamp(job: Mapping[str, Any]) -> float:
    posted_text = str(job.get("posted_at") or "").replace("Z", "+00:00")
    try:
        posted_at = datetime.fromisoformat(posted_text)
    except ValueError:
        return float("-inf")
    if posted_at.tzinfo is None:
        posted_at = posted_at.replace(tzinfo=UTC)
    return posted_at.timestamp()


def _take_interleaved(
    candidates: list[dict[str, Any]],
    limit: int,
    state: dict[str, Any],
) -> list[dict[str, Any]]:
    role_names = list(dict.fromkeys(str(job.get("search_role") or job.get("role_guess") or "") for job in candidates))
    grouped = {
        role: [job for job in candidates if str(job.get("search_role") or job.get("role_guess") or "") == role]
        for role in role_names
    }
    offsets = {role: 0 for role in role_names}
    selected: list[dict[str, Any]] = []
    while len(selected) < max(0, limit) and len(state["selected"]) < JOB_MAX_TOTAL:
        progressed = False
        for role in role_names:
            jobs_for_role = grouped[role]
            while offsets[role] < len(jobs_for_role):
                job = jobs_for_role[offsets[role]]
                offsets[role] += 1
                external_id = str(job.get("external_id") or "")
                title = re.sub(r"\W+", " ", _compact(job.get("title") or "")).casefold()
                company = _compact(job.get("company") or "").casefold()
                company_key = company or external_id
                title_key = (title, company)
                if not external_id or external_id in state["ids"] or not title or title_key in state["titles"]:
                    continue
                if state["companies"].get(company_key, 0) >= max(1, JOB_MAX_PER_COMPANY):
                    state["company_rejected"].add(external_id)
                    continue
                state["ids"].add(external_id)
                state["titles"].add(title_key)
                state["companies"][company_key] = state["companies"].get(company_key, 0) + 1
                state["selected"].append(job)
                selected.append(job)
                progressed = True
                break
            if len(selected) >= limit or len(state["selected"]) >= JOB_MAX_TOTAL:
                break
        if not progressed:
            break
    return selected


def _select_varied_jobs(
    ranked: list[dict[str, Any]],
    *,
    include_older: bool = False,
    drop_counts: dict[str, int] | None = None,
) -> list[dict[str, Any]]:
    fresh = [job for job in ranked if job.get("age_bucket") == f"Last {JOB_FRESH_DAYS} days"]
    recent = [job for job in ranked if job.get("age_bucket") == f"8 to {JOB_MAX_AGE_DAYS} days"]
    older = [job for job in ranked if job.get("age_bucket") == f"Older (16 to {MAX_JOB_SNAPSHOT_AGE_DAYS} days)"]
    state: dict[str, Any] = {
        "ids": set(), "titles": set(), "companies": {}, "selected": [],
        "company_rejected": set(),
    }
    fresh_selected = _take_interleaved(fresh, JOB_FRESH_SLOTS, state)
    recent_selected = _take_interleaved(recent, JOB_RECENT_SLOTS, state)
    fresh_short = max(0, JOB_FRESH_SLOTS - len(fresh_selected))
    recent_short = max(0, JOB_RECENT_SLOTS - len(recent_selected))
    fill_from_recent = _take_interleaved(recent, fresh_short, state) if fresh_short else []
    fill_from_fresh = _take_interleaved(fresh, recent_short, state) if recent_short else []
    combined = fresh_selected + recent_selected + fill_from_recent + fill_from_fresh
    if include_older and len(combined) < max(0, JOB_MIN_RESULTS):
        older_limit = min(
            max(0, JOB_MAX_TOTAL - len(state["selected"])),
            max(0, JOB_MIN_RESULTS - len(combined)),
        )
        combined.extend(_take_interleaved(older, older_limit, state))
    if drop_counts is not None:
        drop_counts["company_cap"] = drop_counts.get("company_cap", 0) + len(state["company_rejected"])
    return combined[:max(0, JOB_MAX_TOTAL)]


def _age_group_counts(
    jobs: list[Mapping[str, Any]],
    *,
    include_older: bool = False,
) -> list[dict[str, Any]]:
    groups = [
        {
            "label": f"Last {JOB_FRESH_DAYS} days",
            "count": sum(job.get("age_bucket") == f"Last {JOB_FRESH_DAYS} days" for job in jobs),
        },
        {
            "label": f"8 to {JOB_MAX_AGE_DAYS} days",
            "count": sum(job.get("age_bucket") == f"8 to {JOB_MAX_AGE_DAYS} days" for job in jobs),
        },
    ]
    if include_older:
        groups.append({
            "label": f"Older (16 to {MAX_JOB_SNAPSHOT_AGE_DAYS} days)",
            "count": sum(job.get("age_bucket") == f"Older (16 to {MAX_JOB_SNAPSHOT_AGE_DAYS} days)" for job in jobs),
        })
    return groups


def _searched_for(preferences: Mapping[str, Any]) -> str:
    roles = ", ".join(preferences.get("roles") or []) or "your assessed skills"
    location = _compact(preferences.get("location") or "")
    level = str(preferences.get("level") or "fresher").title()
    place = f" in {location}" if location else ""
    return f"Searching for: {roles}{place}, {level}"


_EXPERIENCE_RANGE_RE = re.compile(r"\b(\d{1,2})\s*(?:-|–|—|to)\s*(\d{1,2})\s*(?:years?|yrs?)\b", re.I)
_EXPERIENCE_NUMBER_RE = re.compile(
    r"\b(?:(?:minimum(?:\s+of)?|min\.?|at\s+least)\s*)?(\d{1,2})\s*(\+\s*)?(?:years?|yrs?)\b",
    re.I,
)


def _requires_three_years(text: str, *, title: bool = False) -> bool:
    ranges = list(_EXPERIENCE_RANGE_RE.finditer(text))
    if any(int(match.group(1)) >= 3 for match in ranges):
        return True
    for match in _EXPERIENCE_NUMBER_RE.finditer(text):
        if any(match.start() < span.end() and match.end() > span.start() for span in ranges):
            continue
        years = int(match.group(1))
        if years < 3:
            continue
        prefix = text[max(0, match.start() - 18):match.start()].casefold()
        suffix = text[match.end():match.end() + 28].casefold()
        qualified = bool(match.group(2)) or re.search(r"\b(minimum(?:\s+of)?|min\.?|at\s+least)\s*$", prefix)
        experience_context = "experience" in prefix or "experience" in suffix
        if title or qualified or experience_context:
            return True
    return False


def _level_matches(job: Mapping[str, Any], level: str) -> bool:
    """Exclude explicit three-year experience requirements for entry-level searches."""
    title = str(job.get("title") or "")
    if level == "fresher" and re.search(r"\b(senior|lead|manager|principal|director)\b", title, re.I):
        return False
    if level in {"fresher", "internship"}:
        description = str(job.get("description") or job.get("snippet") or "")[:800]
        if _requires_three_years(title, title=True) or _requires_three_years(description):
            return False
    employment = str(job.get("employment_type") or "").casefold()
    if level == "internship" and employment and "intern" not in employment:
        return False
    return True


def job_demo_mode_enabled() -> bool:
    return os.environ.get("JOB_DEMO_MODE", "").strip() == "1"


def _demo_snapshot_result(
    scores: Mapping[str, Any],
    available_skills: int,
    *,
    level: str,
    selected_roles: list[str],
    searched_for: str | None = None,
    snapshot_reason: str = "demo_mode",
    source_mode: str = JOB_DEFAULT_SOURCE_MODE,
    cache_hits: int = 0,
    requests_used: int = 0,
) -> dict[str, Any]:
    """Read offline jobs and rescore them locally without contacting JSearch."""
    snapshot: dict[str, Any] = {}
    try:
        loaded = json.loads(DEMO_SNAPSHOT_PATH.read_text(encoding="utf-8"))
        if isinstance(loaded, dict):
            snapshot = loaded
    except (OSError, json.JSONDecodeError):
        pass

    _, role_templates = load_role_templates()
    selected_names = list(dict.fromkeys(str(name) for name in selected_roles if str(name).strip()))
    selected_set = set(selected_names)
    source_config = _job_source_config()
    records_by_role: dict[str, list[dict[str, Any]]] = {}
    tagged_roles_found: set[str] = set()
    has_role_tags = False
    seen: set[str] = set()
    capture_value = str(snapshot.get("captured_at") or "")
    try:
        capture_time = datetime.fromisoformat(capture_value.replace("Z", "+00:00"))
        if capture_time.tzinfo is None:
            capture_time = capture_time.replace(tzinfo=UTC)
        capture_date = capture_time.date().isoformat()
    except (TypeError, ValueError):
        capture_time = None
        capture_date = "date unavailable"
    snapshot_jobs = snapshot.get("jobs")
    for item in snapshot_jobs if isinstance(snapshot_jobs, list) else []:
        if not isinstance(item, dict):
            continue
        provider_name = _clean_text(item.get("provider") or item.get("source"), 40).casefold()
        labelled_sample = any(
            re.search(r"\b(sample|demo)\b", str(item.get(field) or ""), re.I)
            for field in ("title", "company", "publisher")
        )
        if bool(item.get("sample_data")) or provider_name != "jsearch" or labelled_sample:
            continue
        external_id = _clean_text(item.get("external_id"), 1000)
        if not external_id or external_id in seen:
            continue
        title = _clean_text(item.get("title"), 240)
        role_tag = _clean_text(item.get("role"), 120)
        if role_tag:
            has_role_tags = True
            tagged_roles_found.add(role_tag)
            if role_tag not in selected_set:
                continue
            role_name = role_tag
        else:
            # Older snapshots have no role tag. Keep those listings eligible
            # for every selected role instead of dropping them by title guess.
            role_name = _clean_text(item.get("role_guess"), 120)
            if not role_name:
                inferred_role = recognize_role(title, role_templates)
                role_name = str(inferred_role["role"]) if inferred_role else ""
        item_capture = str(item.get("captured_at") or capture_value)
        try:
            age_reference = datetime.fromisoformat(item_capture.replace("Z", "+00:00"))
            if age_reference.tzinfo is None:
                age_reference = age_reference.replace(tzinfo=UTC)
        except (TypeError, ValueError):
            age_reference = capture_time
        if age_reference is None:
            continue
        description = _clean_text(item.get("description") or item.get("snippet"), 8000)
        job = {
            "source": "jsearch",
            "external_id": external_id,
            "title": title,
            "company": _clean_text(item.get("company"), 200),
            "location": _clean_text(item.get("location"), 200),
            "description": description,
            "snippet": _display_snippet(description),
            "url": _clean_url(item.get("url")),
            "posted_at": _clean_text(item.get("posted_at"), 80),
            "publisher": _clean_text(item.get("publisher"), 120),
            "apply_options": _clean_apply_options(item.get("apply_options")),
            "employment_type": _clean_text(item.get("employment_type"), 80),
            "provider": "jsearch",
            "role": role_name,
            "sample_data": False,
        }
        aged = _prepare_job_for_search(
            job,
            age_reference,
            level,
            include_older=JOB_ALLOW_OLDER_FALLBACK,
            source_config=source_config,
        )
        if aged is not None:
            seen.add(external_id)
            aged["search_role"] = role_name or "Uncategorized"
            records_by_role.setdefault(aged["search_role"], []).append(aged)

    missing_tagged_roles = [name for name in selected_names if name not in tagged_roles_found]
    role_notice = (
        "No saved jobs for: " + ", ".join(missing_tagged_roles) + "."
        if has_role_tags and missing_tagged_roles
        else None
    )
    all_real_records = [job for jobs_for_role in records_by_role.values() for job in jobs_for_role]
    real_records, sources_available = _filter_by_mode(all_real_records, source_config, source_mode)
    credible_records, _credible_sources = _filter_by_mode(all_real_records, source_config, "credible")
    all_mode_records, _all_sources = _filter_by_mode(all_real_records, source_config, "all")
    snapshot_dropped = _empty_drops()
    filtered_by_role: dict[str, list[dict[str, Any]]] = {}
    for job in real_records:
        filtered_by_role.setdefault(str(job.get("search_role") or "Uncategorized"), []).append(job)
    if real_records:
        ranked_candidates = _ranked_per_role(filtered_by_role, scores, available_skills)
        company_drops: dict[str, int] = {}
        ranked = _select_varied_jobs(
            ranked_candidates,
            include_older=JOB_ALLOW_OLDER_FALLBACK,
            drop_counts=company_drops,
        )
        snapshot_dropped["source_filter"] = max(0, len(all_real_records) - len(real_records))
        snapshot_dropped["other"] += max(0, len(real_records) - len(ranked_candidates))
        snapshot_dropped["company_cap"] = company_drops.get("company_cap", 0)
        snapshot_dropped["other"] += max(
            0,
            len(ranked_candidates) - len(ranked) - snapshot_dropped["company_cap"],
        )
        banner = (
            f"Saved real results captured on {capture_date} (snapshot reason: {snapshot_reason}; "
            f"ages as of {capture_date}). Match scores are calculated live for your profile."
        )
        sample_data = False
    elif all_real_records:
        ranked = []
        sample_data = False
        snapshot_dropped["source_filter"] = len(all_real_records)
        banner = f"No saved jobs matched Credible only mode. Snapshot reason: {snapshot_reason}; capture date: {capture_date}."
    elif source_mode != "all":
        ranked = []
        sample_data = False
        banner = f"No credible snapshot jobs are available. Snapshot reason: {snapshot_reason}; capture date: {capture_date}."
    else:
        sample_candidates = [
            job for job in SAMPLE_JOBS
            if (recognized := recognize_role(str(job.get("title") or ""), role_templates))
            and str(recognized["role"]) in selected_set
            and _level_matches(job, level)
        ]
        sample_roles = [{**job, "age_bucket": f"Last {JOB_FRESH_DAYS} days", "search_role": "Sample"} for job in sample_candidates]
        show_samples = source_mode == "all"
        ranked_matches = rank_jobs(sample_roles, scores) if available_skills >= 4 else []
        sample_ranked = _select_varied_jobs(ranked_matches or _unscored(sample_roles), include_older=False) if show_samples else []
        ranked = sample_ranked
        sample_data = bool(ranked)
        if not show_samples:
            snapshot_dropped["sample"] = len(sample_candidates)
        else:
            snapshot_dropped["other"] += max(0, len(sample_candidates) - len(sample_ranked))
        if sample_data:
            banner = f"Sample listings, not live. Snapshot reason: {snapshot_reason}; capture date: {capture_date}."
        else:
            banner = f"No saved jobs in the captured snapshot. Snapshot reason: {snapshot_reason}; capture date: {capture_date}."
    result: dict[str, Any] = {
        "jobs": ranked[:max(0, JOB_MAX_TOTAL)],
        "banner": banner,
        "cache_hits": max(0, int(cache_hits)),
        "attribution": "Jobs via JSearch",
        "sample_data": sample_data,
        "source": "snapshot",
        "source_mode": source_mode,
        "snapshot_reason": snapshot_reason,
        "capture_date": capture_date,
        "age_groups": _age_group_counts(ranked, include_older=JOB_ALLOW_OLDER_FALLBACK and any(
            job.get("age_bucket") == f"Older (16 to {MAX_JOB_SNAPSHOT_AGE_DAYS} days)" for job in ranked
        )),
    }
    if role_notice:
        result["notice"] = role_notice
    if searched_for:
        result["searched_for"] = searched_for
    shortfall = "source_filter" if source_mode == "credible" and all_real_records else "market"
    return _add_search_metadata(
        result,
        result["jobs"],
        sources_available=sources_available,
        all_credible_count=len({str(job.get("external_id") or id(job)) for job in _filter_by_mode(all_real_records, source_config, "credible")[0]}),
        requests_used=requests_used,
        source_mode=source_mode,
        counts={"credible": len(credible_records), "all": len(all_mode_records)},
        dropped=snapshot_dropped,
        shortfall_reason=shortfall,
    )


def find_jobs(
    user_id: int,
    *,
    source_mode: str | None = None,
    cache_only: bool = False,
) -> dict[str, Any]:
    """Search the shared JSearch pool, filter by source mode, and score for this user."""
    source_config = _job_source_config()
    mode = str(source_mode or JOB_DEFAULT_SOURCE_MODE).strip().casefold()
    if mode not in {"credible", "all"}:
        raise ValueError("Choose Credible sources or All sources.")

    profile = load_profile(user_id)
    scores = profile.get("skills", {})
    available_skills = sum(skill_score(value) is not None for value in scores.values())
    preferences = get_job_preferences(user_id)
    has_preferences = bool(
        preferences
        and (
            preferences.get("roles")
            or preferences.get("keywords")
            or preferences.get("location")
            or preferences.get("level") != "fresher"
        )
    )
    searched_for = _searched_for(preferences) if has_preferences and preferences else None
    level = str(preferences.get("level") or "fresher") if preferences else "fresher"
    keywords = preferences.get("keywords", "") if has_preferences and preferences else ""
    location = preferences.get("location", "") if has_preferences and preferences else ""
    _, role_templates = load_role_templates()
    by_name = {str(role["role"]): role for role in role_templates}
    if preferences and preferences.get("roles"):
        selected_roles = [by_name[name] for name in preferences["roles"] if name in by_name]
    else:
        ranked_roles = rank_roles(scores)
        selected_roles = [role for role in ranked_roles if role.get("eligible")][:3]
        if not selected_roles:
            selected_roles = list(role_templates[:3])
    selected_roles = selected_roles[:3]
    selected_role_names = [str(role["role"]) for role in selected_roles]

    if job_demo_mode_enabled():
        return _demo_snapshot_result(
            scores,
            available_skills,
            level=level,
            selected_roles=selected_role_names,
            searched_for=searched_for,
            snapshot_reason="demo_mode",
            source_mode=mode,
        )

    api_key_available = bool(get_jsearch_api_key())
    # With credentials, preserve the existing low-profile prompt before searching.
    # Without credentials, still allow saved jobs and the established sample fallback.
    if available_skills < 4 and not has_preferences and not cache_only and api_key_available:
        result: dict[str, Any] = {
            "jobs": [],
            "banner": "Take assessments in at least four skills before searching for role matches.",
            "cache_hits": 0,
            "attribution": "Jobs via JSearch",
            "sample_data": False,
            "source": "cache",
            "snapshot_reason": None,
            "capture_date": None,
            "age_groups": _age_group_counts([]),
        }
        if searched_for:
            result["searched_for"] = searched_for
        return _add_search_metadata(
            result,
            [],
            source_mode=mode,
            counts={"credible": 0, "all": 0},
            dropped=_empty_drops(),
            shortfall_reason="market",
        )

    read_only = bool(cache_only or not api_key_available)
    queries: list[tuple[str, str]] = []
    for role in selected_roles:
        query = _build_query(role, keywords, location, level)
        if query:
            queries.append((str(role["role"]), query))

    cache_hit_count = [0]
    live_request_count = [0]
    live_success_count = [0]
    now = datetime.now(UTC)
    errors: list[str] = []
    dropped = _empty_drops()
    unique_by_id: dict[str, dict[str, Any]] = {}
    seen_titles: set[tuple[str, str]] = set()
    request_ids: set[str] = set()
    role_states: list[dict[str, Any]] = []

    def collect_records(
        role_name: str,
        records: list[dict[str, Any]],
        *,
        from_pool: bool = False,
    ) -> None:
        if not from_pool and records:
            _persist_shared_jobs(records, role_name)
        for record in records:
            candidate = dict(record)
            raw_external_id = str(candidate.get("external_id") or "")
            if raw_external_id and not from_pool:
                request_ids.add(raw_external_id)
            tags = candidate.get("role_tags")
            if not isinstance(tags, list):
                tags = []
            tags = [str(tag) for tag in tags if str(tag).strip()]
            if role_name and role_name not in tags:
                tags.append(role_name)
            candidate["role_tags"] = tags
            candidate["search_role"] = str(candidate.get("search_role") or role_name)
            candidate["from_saved_pool"] = bool(from_pool or candidate.get("from_saved_pool"))
            reason = _job_cleaning_drop_reason(candidate, now, level, source_config=source_config)
            if reason:
                dropped[reason] += 1
                continue
            prepared = _prepare_job_for_search(
                candidate,
                now,
                level,
                include_older=True,
                source_config=source_config,
            )
            if prepared is None:
                dropped["age"] += 1
                continue
            external_id = str(prepared.get("external_id") or "")
            if not external_id:
                dropped["other"] += 1
                continue
            if external_id in unique_by_id:
                existing = unique_by_id[external_id]
                existing_tags = existing.get("role_tags", [])
                existing["role_tags"] = list(dict.fromkeys([*existing_tags, *tags]))
                dropped["duplicate"] += 1
                continue
            title_key = (
                re.sub(r"\W+", " ", _compact(prepared.get("title") or "")).casefold(),
                _compact(prepared.get("company") or "").casefold(),
            )
            if title_key[0] and title_key in seen_titles:
                dropped["duplicate"] += 1
                continue
            seen_titles.add(title_key)
            unique_by_id[external_id] = prepared

    def build_selection() -> tuple[list[dict[str, Any]], list[dict[str, Any]], int, int]:
        all_candidates = list(unique_by_id.values())
        credible_filtered, credible_sources = _filter_by_mode(all_candidates, source_config, "credible")
        all_filtered, all_sources = _filter_by_mode(all_candidates, source_config, "all")
        active = credible_filtered if mode == "credible" else all_filtered
        filtered_by_role: dict[str, list[dict[str, Any]]] = {}
        for job in active:
            role_name = str(job.get("search_role") or "")
            if role_name not in selected_role_names:
                matching_tags = [tag for tag in job.get("role_tags", []) if tag in selected_role_names]
                if matching_tags:
                    role_name = matching_tags[0]
                else:
                    recognized = recognize_role(str(job.get("title") or ""), role_templates)
                    role_name = str(recognized["role"]) if recognized and str(recognized["role"]) in selected_role_names else ""
            if role_name:
                filtered_by_role.setdefault(role_name, []).append({**job, "search_role": role_name})
        ranked_jobs = _ranked_per_role(filtered_by_role, scores, available_skills)
        selected_jobs = _select_varied_jobs(ranked_jobs, include_older=True)
        return selected_jobs, (credible_sources if mode == "credible" else all_sources), len(credible_filtered), len(all_filtered)

    def sample_fallback(reason: str) -> dict[str, Any]:
        result = _sample_result(
            scores,
            available_skills,
            searched_for=searched_for,
            snapshot_reason=reason,
            source_mode=mode,
            cache_hits=cache_hit_count[0],
            requests_used=live_request_count[0],
        )
        combined_drops = _empty_drops()
        fallback_drops = result.get("dropped", {})
        for key in DROP_REASONS:
            combined_drops[key] = max(0, int(dropped.get(key, 0) or 0)) + max(
                0, int(fallback_drops.get(key, 0) or 0)
            )
        return _add_search_metadata(
            result,
            result.get("jobs", []),
            sources_available=[],
            all_credible_count=0,
            requests_used=live_request_count[0],
            source_mode=mode,
            counts={"credible": 0, "all": 0},
            dropped=combined_drops,
            shortfall_reason=result.get("shortfall_reason"),
        )

    def fetch_state_page(state: dict[str, Any], *, initial: bool = False) -> None:
        if not initial and (state.get("exhausted") or not state.get("cursor")):
            state["exhausted"] = True
            return
        before_requests = live_request_count[0]
        fetched = _fetch_query(
            state["query"],
            cache_hit_count,
            location=location,
            country=JSEARCH_COUNTRY,
            level=level,
            date_posted=JSEARCH_DATE_POSTED,
            live_request_count=live_request_count,
            live_success_count=live_success_count,
            now=now,
            max_pages=1,
            start_page=state["page_number"],
            start_cursor=state.get("cursor"),
            cache_only=read_only,
            request_budget=max(0, JOB_MAX_REQUESTS_PER_CLICK),
            return_state=True,
            preserve_raw=True,
        )
        if len(fetched) == 3:
            records, error, next_cursor = fetched
        else:
            records, error = fetched
            next_cursor = None
        if error:
            errors.append(str(error))
        record_list = list(records)
        collect_records(state["role_name"], record_list)
        state["page_count"] += 1
        if not initial:
            state["extra_pages"] += 1
        state["page_number"] += 1
        state["cursor"] = next_cursor
        state["exhausted"] = not bool(next_cursor)
        if live_request_count[0] > before_requests and not read_only:
            time.sleep(0.25)

    for role_name, query in queries:
        state = {
            "role_name": role_name,
            "query": query,
            "cursor": None,
            "page_number": 1,
            "page_count": 0,
            "extra_pages": 0,
            "exhausted": False,
        }
        role_states.append(state)
        for _page in range(max(1, int(JOB_PAGES_PER_ROLE))):
            fetch_state_page(state, initial=True)
            if state["exhausted"] or not state["cursor"]:
                break

    # A source-mode change is cache-only and uses the same persisted pool.
    pooled = _pool_candidates(selected_role_names, location, role_templates, request_ids)
    for pooled_job in pooled:
        role_name = str(pooled_job.get("search_role") or "")
        collect_records(role_name, [pooled_job], from_pool=True)

    selected_jobs, sources_available, credible_count, all_count = build_selection()
    if not read_only:
        for _round in range(max(0, JOB_MAX_EXTRA_PAGES)):
            if credible_count >= max(0, JOB_MIN_RESULTS):
                break
            made_progress = False
            for state in role_states:
                if state["exhausted"] or state["extra_pages"] >= max(0, JOB_MAX_EXTRA_PAGES):
                    continue
                fetch_state_page(state)
                made_progress = True
                # Include any jobs saved by this search in the same in-memory pool.
                selected_jobs, sources_available, credible_count, all_count = build_selection()
                if credible_count >= max(0, JOB_MIN_RESULTS):
                    break
            if not made_progress:
                break

    all_candidates = list(unique_by_id.values())
    credible_records, _ = _filter_by_mode(all_candidates, source_config, "credible")
    all_records, all_sources_available = _filter_by_mode(all_candidates, source_config, "all")
    selected_mode_records = credible_records if mode == "credible" else all_records
    counts = {"credible": len(credible_records), "all": len(all_records)}
    sources_available = _filter_by_mode(all_candidates, source_config, mode)[1]

    # Keep accounting mutually exclusive so raw_count always equals kept + dropped.
    active_before_roles = len(selected_mode_records)
    selected_by_role: dict[str, list[dict[str, Any]]] = {}
    for job in selected_mode_records:
        role_name = str(job.get("search_role") or "")
        if role_name not in selected_role_names:
            tags = [tag for tag in job.get("role_tags", []) if tag in selected_role_names]
            if tags:
                role_name = tags[0]
            else:
                recognized = recognize_role(str(job.get("title") or ""), role_templates)
                role_name = str(recognized["role"]) if recognized and str(recognized["role"]) in selected_role_names else ""
        if role_name:
            selected_by_role.setdefault(role_name, []).append({**job, "search_role": role_name})
    ranked_jobs = _ranked_per_role(selected_by_role, scores, available_skills)
    dropped["source_filter"] += max(0, len(all_candidates) - active_before_roles)
    dropped["other"] += max(0, active_before_roles - len(ranked_jobs))
    company_drops: dict[str, int] = {}
    selected_jobs = _select_varied_jobs(ranked_jobs, include_older=True, drop_counts=company_drops)
    dropped["company_cap"] += company_drops.get("company_cap", 0)
    dropped["other"] += max(0, len(ranked_jobs) - len(selected_jobs) - company_drops.get("company_cap", 0))

    if not all_candidates and errors:
        reason = "cap_reached" if any("cap" in error.casefold() or "budget" in error.casefold() for error in errors) else "provider_error"
        return sample_fallback(reason)
    if not all_candidates and not api_key_available and not cache_only:
        return sample_fallback("no_key")

    if selected_jobs:
        banner = None
        snapshot_reason = None
    elif mode == "credible" and all_count > 0:
        banner = "No jobs matched Credible only mode. Switch to All sources to see more."
        snapshot_reason = "no_results"
    else:
        banner = "No matching jobs were found in the saved pool or current search."
        snapshot_reason = "no_results"
    if errors and selected_jobs:
        banner = "Some searches were unavailable; saved, cached, or live results are shown where available."
        snapshot_reason = (
            "cap_reached" if any("cap" in error.casefold() or "budget" in error.casefold() for error in errors)
            else "provider_error"
        )
    elif available_skills < 4 and has_preferences and selected_jobs:
        banner = "Add assessments in at least four skills to see profile fit. You can browse these listings without a match score."

    connection = connect_db()
    try:
        computed_at = datetime.now(UTC).isoformat()
        with connection:
            for job in selected_jobs:
                if job.get("fit") is None:
                    continue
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
                        computed_at,
                    ),
                )
    finally:
        connection.close()

    if len(selected_jobs) >= max(0, JOB_MIN_RESULTS):
        shortfall_reason = None
    elif mode == "credible" and all_count > 0:
        shortfall_reason = "source_filter"
    elif live_request_count[0] >= max(0, JOB_MAX_REQUESTS_PER_CLICK) or any(
        "cap" in error.casefold() or "budget" in error.casefold() for error in errors
    ):
        shortfall_reason = "request_budget"
    elif dropped["age"]:
        shortfall_reason = "age_window"
    else:
        shortfall_reason = "market"
    result: dict[str, Any] = {
        "jobs": selected_jobs[:max(0, JOB_MAX_TOTAL)],
        "banner": banner,
        "cache_hits": cache_hit_count[0],
        "attribution": "Jobs via JSearch",
        "sample_data": False,
        "source": "live" if live_success_count[0] else "cache",
        "source_mode": mode,
        "snapshot_reason": snapshot_reason,
        "capture_date": None,
        "age_groups": _age_group_counts(selected_jobs, include_older=True),
    }
    if searched_for:
        result["searched_for"] = searched_for
    return _add_search_metadata(
        result,
        result["jobs"],
        sources_available=sources_available or all_sources_available,
        all_credible_count=len(credible_records),
        requests_used=live_request_count[0],
        source_mode=mode,
        counts=counts,
        dropped=dropped,
        shortfall_reason=shortfall_reason,
    )
