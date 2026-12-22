"""Offline tests for the quota-mocked JSearch snapshot capture utility."""

from __future__ import annotations

import json
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from scripts import capture_jobs_snapshot as capture


TEST_NOW = datetime(2026, 10, 24, 12, 0, tzinfo=UTC)


class _FrozenDateTime(datetime):
    @classmethod
    def now(cls, tz=None):
        if tz is None:
            return TEST_NOW.replace(tzinfo=None)
        return TEST_NOW.astimezone(tz)


def _job(external_id: str, title: str, *, posted_at: str | None = None, **overrides):
    return {
        "provider": "jsearch",
        "source": "jsearch",
        "external_id": external_id,
        "title": title,
        "company": "Example employer",
        "location": "Bengaluru",
        "description": "A real entry-level role.",
        "snippet": "A real entry-level role.",
        "url": "https://jobs.example.invalid/apply",
        "posted_at": posted_at or TEST_NOW.isoformat(),
        "publisher": "LinkedIn",
        "sample_data": False,
        **overrides,
    }


def _mock_quota(monkeypatch: pytest.MonkeyPatch):
    reservations = []
    finishes = []

    def reserve(*, daily_cap: int, monthly_cap: int):
        reservation = f"reservation-{len(reservations) + 1}"
        reservations.append((reservation, daily_cap, monthly_cap))
        return reservation

    monkeypatch.setattr(capture, "init_db", lambda: None)
    monkeypatch.setattr(capture.jobs, "_reserve_api_call", reserve)
    monkeypatch.setattr(
        capture.jobs,
        "_finish_api_call",
        lambda reservation, *, sent: finishes.append((reservation, sent)),
    )
    return reservations, finishes


def test_two_queries_per_selected_role_and_roles_option(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
):
    monkeypatch.setattr(capture, "datetime", _FrozenDateTime)
    monkeypatch.setattr(capture, "OUTPUT_PATH", tmp_path / "jobs_snapshot.json")
    monkeypatch.setattr(capture, "get_jsearch_api_key", lambda: "mock-only-key")
    delays = []
    monkeypatch.setattr(capture.time, "sleep", lambda seconds: delays.append(seconds))
    reservations, finishes = _mock_quota(monkeypatch)
    calls = []

    def search(query: str, country: str, *, allow_demo: bool):
        calls.append((query, country, allow_demo))
        return [_job(f"captured-{len(calls)}", "Junior Frontend Developer")]

    monkeypatch.setattr(capture.jobs, "_search", search)
    selected = ["Frontend Developer", "Full Stack Developer", "Data Analyst"]
    result = capture.main(["--roles", ",".join(selected)])

    assert result == 0
    assert calls == [
        ("frontend developer fresher in Bengaluru", "in", True),
        ("frontend developer fresher fresher India", "in", True),
        ("full stack developer fresher in Bengaluru", "in", True),
        ("full stack developer fresher fresher India", "in", True),
        ("data analyst fresher in Bengaluru", "in", True),
        ("data analyst fresher fresher India", "in", True),
    ]
    assert len(reservations) == 6
    assert finishes == [(f"reservation-{index}", True) for index in range(1, 7)]
    assert delays == [1, 1, 1, 1, 1]
    payload = json.loads((tmp_path / "jobs_snapshot.json").read_text(encoding="utf-8"))
    assert {job["role"] for job in payload["jobs"]} == set(selected)
    assert len(payload["jobs"]) == 6
    output = capsys.readouterr().out
    _, templates = capture.jobs.load_role_templates()
    for template in templates:
        role = template["role"]
        expected_requests = 2 if role in selected else 0
        assert f"- {role}: requests made={expected_requests};" in output


def test_merge_keeps_tagged_jobs_and_imports_backup_by_matcher_title(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
):
    output_path = tmp_path / "jobs_snapshot.json"
    backup_path = tmp_path / "jobs_snapshot.backup.json"
    monkeypatch.setattr(capture, "OUTPUT_PATH", output_path)
    monkeypatch.setattr(capture, "BACKUP_PATH", backup_path)
    monkeypatch.setattr(capture, "datetime", _FrozenDateTime)
    monkeypatch.setattr(capture, "get_jsearch_api_key", lambda: "mock-only-key")
    monkeypatch.setattr(capture.time, "sleep", lambda _seconds: None)
    _mock_quota(monkeypatch)

    recent = (TEST_NOW - timedelta(days=2)).isoformat()
    output_path.write_text(
        json.dumps(
            {
                "captured_at": TEST_NOW.date().isoformat(),
                "jobs": [
                    _job("existing-tagged", "Junior Frontend Developer", posted_at=recent, role="Frontend Developer"),
                    _job("existing-untagged", "Junior Frontend Developer", posted_at=recent),
                    _job("existing-sample", "Sample Frontend Developer", posted_at=recent, role="Frontend Developer", sample_data=True),
                ],
            }
        ),
        encoding="utf-8",
    )
    backup_path.write_text(
        json.dumps(
            {
                "jobs": [
                    _job("backup-frontend", "Junior Frontend Developer", posted_at=recent),
                    {
                        "job_id": "backup-fullstack",
                        "job_title": "Junior Full Stack Developer",
                        "job_description": "Build web applications.",
                        "job_apply_link": "https://jobs.example.invalid/full-stack",
                        "job_location": "Bengaluru, India",
                        "job_posted_at_datetime_utc": recent,
                        "job_publisher": "LinkedIn",
                    },
                    _job("backup-sample", "Demo Frontend Developer", posted_at=recent),
                    _job("backup-unmatched", "Dentist", posted_at=recent),
                ]
            }
        ),
        encoding="utf-8",
    )
    monkeypatch.setattr(capture.jobs, "_search", lambda *_args, **_kwargs: [])

    result = capture.main(["--roles", "Frontend Developer", "--merge"])

    assert result == 0
    payload = json.loads(output_path.read_text(encoding="utf-8"))
    by_id = {job["external_id"]: job for job in payload["jobs"]}
    assert set(by_id) == {"existing-tagged", "backup-frontend", "backup-fullstack"}
    assert by_id["backup-frontend"]["role"] == "Frontend Developer"
    assert by_id["backup-fullstack"]["role"] == "Full Stack Developer"
    assert all(job["sample_data"] is False for job in payload["jobs"])


def test_cap_refusal_releases_reservations_before_any_search(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
):
    monkeypatch.setattr(capture, "OUTPUT_PATH", tmp_path / "jobs_snapshot.json")
    monkeypatch.setattr(capture, "get_jsearch_api_key", lambda: "mock-only-key")
    monkeypatch.setattr(capture, "init_db", lambda: None)
    monkeypatch.setattr(capture.time, "sleep", lambda _seconds: None)
    reservations = []
    finishes = []

    def reserve(*, daily_cap: int, monthly_cap: int):
        reservations.append((daily_cap, monthly_cap))
        return "reserved-one" if len(reservations) == 1 else None

    monkeypatch.setattr(capture.jobs, "_reserve_api_call", reserve)
    monkeypatch.setattr(
        capture.jobs,
        "_finish_api_call",
        lambda reservation, *, sent: finishes.append((reservation, sent)),
    )
    monkeypatch.setattr(
        capture.jobs,
        "_search",
        lambda *_args, **_kwargs: pytest.fail("A search started before all planned requests were reserved."),
    )

    result = capture.main(["--roles", "Frontend Developer,Full Stack Developer"])

    assert result == 1
    assert reservations == [(25, 180), (25, 180)]
    assert finishes == [("reserved-one", False)]
    assert not (tmp_path / "jobs_snapshot.json").exists()
