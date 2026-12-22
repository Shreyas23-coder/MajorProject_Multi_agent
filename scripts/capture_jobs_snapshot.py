"""Capture a dated, real JSearch snapshot for the offline jobs demo."""

from __future__ import annotations

import argparse
import json
import re
import sys
import time
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any, Mapping, Sequence

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from app.config import JOB_MAX_AGE_DAYS, get_jsearch_api_key
from app.db import init_db
from app.phase2 import jobs
from app.phase2.matcher import NOISE_TERMS

OUTPUT_PATH = PROJECT_ROOT / "Data" / "demo" / "jobs_snapshot.json"
BACKUP_PATH = PROJECT_ROOT / "Data" / "demo" / "jobs_snapshot.backup.json"
COUNTRY = "in"
LOCATION = "Bengaluru"
MAX_JOBS_PER_ROLE = 8
DAILY_CAP = 25
MONTHLY_CAP = 180
DROP_REASONS = (
    "senior title",
    "years rule",
    f"older than {JOB_MAX_AGE_DAYS} days",
    "duplicate",
    "sample",
    "role cap",
)
_SENIOR_TITLE_RE = re.compile(
    r"(?<!\w)(?:" + "|".join(re.escape(term) for term in NOISE_TERMS) + r")(?!\w)",
    re.I,
)


def _within_capture_window(job: Mapping[str, Any], now: datetime) -> bool:
    value = str(job.get("posted_at") or "")
    try:
        posted = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except (TypeError, ValueError):
        return False
    if posted.tzinfo is None:
        posted = posted.replace(tzinfo=UTC)
    return now - timedelta(days=JOB_MAX_AGE_DAYS) <= posted <= now


def _is_demo_or_sample(job: Mapping[str, Any]) -> bool:
    if bool(job.get("sample_data")):
        return True
    marker = re.compile(r"\b(sample|demo)\b", re.I)
    return any(
        marker.search(str(job.get(field) or ""))
        for field in ("source", "provider", "title", "company", "publisher")
    )


def _capture_roles(role_names: Sequence[str] | None = None) -> list[dict[str, Any]]:
    """Return the selected role templates with their two requested queries."""
    _, templates = jobs.load_role_templates()
    by_name = {str(role["role"]): role for role in templates}
    if role_names is None:
        selected = list(templates)
    else:
        unknown = [name for name in role_names if name not in by_name]
        if unknown:
            raise ValueError("Unknown role selection.")
        selected = [by_name[name] for name in role_names]
    prepared = []
    for role in selected:
        search_queries = [str(item).strip() for item in role.get("search_queries", []) if str(item).strip()]
        base = search_queries[0] if search_queries else str(role.get("role") or "").strip()
        if base:
            prepared.append(
                {
                    "role": str(role["role"]),
                    "queries": [f"{base} in {LOCATION}", f"{base} fresher India"],
                }
            )
    return prepared


def _new_stats(role_names: Sequence[str]) -> dict[str, dict[str, Any]]:
    return {
        name: {
            "requests": 0,
            "raw": 0,
            "kept": 0,
            "dropped": {reason: 0 for reason in DROP_REASONS},
        }
        for name in role_names
    }


def _increment_drop(stats: dict[str, dict[str, Any]], role: str, reason: str) -> None:
    stats.setdefault(role, _new_stats([role])[role])
    stats[role]["dropped"][reason] = stats[role]["dropped"].get(reason, 0) + 1


def _print_summary(requests_made: int, stats: dict[str, dict[str, Any]]) -> None:
    print(f"Requests made: {requests_made}")
    print("Capture results per role:")
    for role, values in stats.items():
        dropped = ", ".join(f"{reason}={values['dropped'].get(reason, 0)}" for reason in DROP_REASONS)
        print(
            f"- {role}: requests made={values['requests']}; raw jobs returned={values['raw']}; "
            f"jobs kept={values['kept']}; dropped: {dropped}"
        )
    print(f"File path: {OUTPUT_PATH}")


def _role_from_title(title: str, templates: Sequence[Mapping[str, Any]]) -> str | None:
    recognized = jobs.recognize_role(title, templates)
    return str(recognized["role"]) if recognized else None


def _role_for_archive(
    item: Mapping[str, Any],
    templates: Sequence[Mapping[str, Any]],
    *,
    use_title: bool,
    stats: dict[str, dict[str, Any]],
) -> str | None:
    title = str(item.get("title") or item.get("job_title") or "")
    if use_title:
        role = _role_from_title(title, templates)
        if role:
            return role
        if _SENIOR_TITLE_RE.search(title):
            stripped_title = _SENIOR_TITLE_RE.sub(" ", title)
            fallback = _role_from_title(stripped_title, templates)
            if fallback:
                _increment_drop(stats, fallback, "senior title")
        return None
    role = jobs._clean_text(item.get("role"), 120)
    known = {str(template["role"]) for template in templates}
    return role if role in known else None


def _prepare_job(item: Mapping[str, Any], captured_date: str) -> dict[str, Any] | None:
    """Normalize either a saved snapshot row or a raw JSearch job record."""
    source_is_raw = any(field in item for field in ("job_title", "job_description", "job_apply_link"))
    if source_is_raw:
        normalized = jobs._normalize_job(item)
        if normalized is None:
            return None
        prepared = dict(normalized)
    else:
        external_id = str(item.get("external_id") or item.get("job_id") or item.get("id") or "").strip()
        if not external_id:
            return None
        description = jobs._clean_text(
            item.get("description") or item.get("snippet") or item.get("job_description"),
            8000,
        )
        prepared = {
            **dict(item),
            "external_id": external_id,
            "title": jobs._clean_text(item.get("title") or item.get("job_title"), 240),
            "company": jobs._clean_text(item.get("company") or item.get("employer_name"), 200),
            "description": description,
            "snippet": jobs._display_snippet(description),
            "url": jobs._clean_url(item.get("url") or item.get("job_apply_link")),
            "location": jobs._clean_text(item.get("location") or item.get("job_location"), 200),
            "posted_at": jobs._clean_text(item.get("posted_at") or item.get("job_posted_at_datetime_utc"), 80),
            "publisher": jobs._clean_text(item.get("publisher") or item.get("job_publisher"), 120),
            "employment_type": jobs._clean_text(item.get("employment_type") or item.get("job_employment_type"), 80),
        }
    prepared["source"] = "jsearch"
    prepared["provider"] = "jsearch"
    prepared["sample_data"] = _is_demo_or_sample(item)
    prepared["captured_at"] = str(item.get("captured_at") or captured_date)
    return prepared


def _drop_reason(job: Mapping[str, Any], now: datetime) -> str | None:
    if _is_demo_or_sample(job):
        return "sample"
    if _SENIOR_TITLE_RE.search(str(job.get("title") or "")):
        return "senior title"
    title = str(job.get("title") or "")
    description = str(job.get("description") or job.get("snippet") or "")[:800]
    if jobs._requires_three_years(title, title=True) or jobs._requires_three_years(description):
        return "years rule"
    if not _within_capture_window(job, now):
        return f"older than {JOB_MAX_AGE_DAYS} days"
    return None


def _posted_datetime(job: Mapping[str, Any]) -> datetime:
    try:
        value = datetime.fromisoformat(str(job.get("posted_at") or "").replace("Z", "+00:00"))
    except (TypeError, ValueError):
        return datetime.min.replace(tzinfo=UTC)
    return value.replace(tzinfo=UTC) if value.tzinfo is None else value


def _load_snapshot(path: Path) -> dict[str, Any]:
    try:
        loaded = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}
    return loaded if isinstance(loaded, dict) else {}


def _add_archive_jobs(
    path: Path,
    candidates: list[dict[str, Any]],
    stats: dict[str, dict[str, Any]],
    templates: Sequence[Mapping[str, Any]],
    captured_date: str,
    now: datetime,
    *,
    require_title_role: bool,
) -> None:
    payload = _load_snapshot(path)
    entries = payload.get("jobs")
    if not isinstance(entries, list):
        return
    for item in entries:
        if not isinstance(item, dict):
            continue
        role = _role_for_archive(item, templates, use_title=require_title_role, stats=stats)
        if not role:
            continue
        prepared = _prepare_job(item, captured_date)
        if prepared is None:
            continue
        reason = _drop_reason(prepared, now)
        if reason:
            _increment_drop(stats, role, reason)
            continue
        prepared["role"] = role
        candidates.append({"role": role, "job": prepared})


def _parse_role_argument(value: str | None) -> list[str] | None:
    if value is None:
        return None
    roles = list(dict.fromkeys(name.strip() for name in value.split(",") if name.strip()))
    if not roles:
        raise ValueError("Role selection is empty.")
    return roles


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Capture a quota-limited JSearch demo snapshot.")
    parser.add_argument("--roles", help="Comma-separated role names to search")
    parser.add_argument("--merge", action="store_true", help="Keep existing tagged jobs and import the backup snapshot")
    args = parser.parse_args(argv)

    try:
        requested_roles = _parse_role_argument(args.roles)
        selected_roles = _capture_roles(requested_roles)
    except ValueError:
        print("Refused: invalid role selection.")
        return 1

    _, templates = jobs.load_role_templates()
    stats = _new_stats([str(role["role"]) for role in templates])
    requests_plan = [
        (role_item, query)
        for role_item in selected_roles
        for query in role_item["queries"]
    ]
    if not get_jsearch_api_key():
        _print_summary(0, stats)
        print("Refused: JSearch API key unavailable.")
        return 1

    init_db()
    reservations: list[str | None] = []
    for _role_item, _query in requests_plan:
        reservation = jobs._reserve_api_call(daily_cap=DAILY_CAP, monthly_cap=MONTHLY_CAP)
        if reservation is None:
            for pending in reservations:
                if pending:
                    jobs._finish_api_call(pending, sent=False)
            _print_summary(0, stats)
            print("Refused: daily or monthly cap would be exceeded by the planned requests.")
            return 1
        reservations.append(reservation)

    captured_at = datetime.now(UTC)
    captured_date = captured_at.date().isoformat()
    candidates: list[dict[str, Any]] = []
    if args.merge:
        _add_archive_jobs(
            OUTPUT_PATH,
            candidates,
            stats,
            templates,
            captured_date,
            captured_at,
            require_title_role=False,
        )
        _add_archive_jobs(
            BACKUP_PATH,
            candidates,
            stats,
            templates,
            captured_date,
            captured_at,
            require_title_role=True,
        )

    requests_made = 0
    try:
        for index, (role_item, query) in enumerate(requests_plan):
            if index:
                time.sleep(1)
            reservation = reservations[index]
            role = role_item["role"]
            try:
                response_jobs = jobs._search(query, COUNTRY, allow_demo=True)
            except Exception as exc:
                sent = jobs._request_was_sent(exc)
                jobs._finish_api_call(reservation, sent=sent)
                reservations[index] = None
                if sent:
                    requests_made += 1
                    stats[role]["requests"] += 1
                continue

            jobs._finish_api_call(reservation, sent=True)
            reservations[index] = None
            requests_made += 1
            stats[role]["requests"] += 1
            stats[role]["raw"] += len(response_jobs)
            for source_job in response_jobs:
                if not isinstance(source_job, Mapping):
                    continue
                prepared = _prepare_job(source_job, captured_date)
                if prepared is None:
                    continue
                reason = _drop_reason(prepared, captured_at)
                if reason:
                    _increment_drop(stats, role, reason)
                    continue
                prepared["role"] = role
                prepared["captured_at"] = captured_date
                candidates.append({"role": role, "job": prepared})
    finally:
        for reservation in reservations:
            if reservation:
                jobs._finish_api_call(reservation, sent=False)

    candidates.sort(key=lambda item: _posted_datetime(item["job"]), reverse=True)
    unique_ids: set[str] = set()
    kept_by_role: dict[str, list[dict[str, Any]]] = {role: [] for role in stats}
    for item in candidates:
        role = item["role"]
        job = item["job"]
        external_id = str(job.get("external_id") or "").strip()
        if not external_id:
            continue
        if external_id in unique_ids:
            _increment_drop(stats, role, "duplicate")
            continue
        unique_ids.add(external_id)
        if len(kept_by_role.setdefault(role, [])) >= MAX_JOBS_PER_ROLE:
            _increment_drop(stats, role, "role cap")
            continue
        kept_by_role[role].append(job)

    snapshot_jobs: list[dict[str, Any]] = []
    for role in stats:
        role_jobs = kept_by_role.get(role, [])
        stats[role]["kept"] = len(role_jobs)
        snapshot_jobs.extend(role_jobs)

    payload = {
        "label": "SAVED REAL JSEARCH RESULTS",
        "provider": "jsearch",
        "captured_at": captured_date,
        "jobs": snapshot_jobs,
    }
    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT_PATH.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    _print_summary(requests_made, stats)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
