"""One manually triggered, quota-reserved JSearch two-page check."""

from __future__ import annotations

import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import httpx

from app.config import JSEARCH_API_ROOT, JSEARCH_COUNTRY, JSEARCH_PAGE_COST_FACTOR, get_jsearch_api_key
from app.phase2.jobs import _finish_api_call, _request_was_sent, _reserve_api_call

REMINDER = "Compare your provider dashboard before and after: +2 means 1 unit per page, +4 means doubled"


def main() -> int:
    key = get_jsearch_api_key()
    if not key:
        print("HTTP status: not sent")
        print("Result count: 0")
        print(f"Reminder: {REMINDER}")
        return 1

    units = 2 * max(1, int(JSEARCH_PAGE_COST_FACTOR))
    reservation_id = _reserve_api_call(units=units)
    if reservation_id is None:
        print("HTTP status: not sent")
        print("Result count: 0")
        print(f"Reminder: {REMINDER}")
        return 1

    request = None
    try:
        request = httpx.get(
            f"{JSEARCH_API_ROOT}/search-v2",
            headers={"x-api-key": key},
            params={
                "query": "frontend developer fresher in Bengaluru",
                "country": JSEARCH_COUNTRY or "in",
                "num_pages": 2,
                "date_posted": "month",
            },
            timeout=60,
        )
        _finish_api_call(reservation_id, sent=True)
        request.raise_for_status()
        payload = request.json()
        data = payload.get("data") if isinstance(payload, dict) else None
        jobs = data.get("jobs") if isinstance(data, dict) else None
        result_count = len(jobs) if isinstance(jobs, list) else 0
        status = request.status_code
    except Exception as exc:
        if request is None:
            _finish_api_call(reservation_id, sent=_request_was_sent(exc))
        response = getattr(exc, "response", None)
        status = getattr(response, "status_code", "unavailable")
        result_count = 0

    print(f"HTTP status: {status}")
    print(f"Result count: {result_count}")
    print(f"Reminder: {REMINDER}")
    return 0 if isinstance(status, int) and 200 <= status < 300 else 1


if __name__ == "__main__":
    raise SystemExit(main())
