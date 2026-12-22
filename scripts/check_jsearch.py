"""Make one quota-accounted, explicit JSearch connectivity check."""

from __future__ import annotations

import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import httpx

from app.config import JSEARCH_API_ROOT, get_jsearch_api_key
from app.db import init_db
from app.phase2 import jobs

DAILY_CAP = 25
MONTHLY_CAP = 180


def main() -> int:
    status = 0
    count = 0
    key = get_jsearch_api_key()
    if key:
        init_db()
        reservation = jobs._reserve_api_call(daily_cap=DAILY_CAP, monthly_cap=MONTHLY_CAP)
        if reservation:
            try:
                response = httpx.get(
                    f"{JSEARCH_API_ROOT}/search-v2",
                    headers={"x-api-key": key},
                    params={
                        "query": "python developer in Bengaluru",
                        "country": "in",
                        "num_pages": 1,
                    },
                    timeout=35,
                )
            except Exception as exc:
                jobs._finish_api_call(reservation, sent=jobs._request_was_sent(exc))
            else:
                jobs._finish_api_call(reservation, sent=True)
                status = response.status_code
                try:
                    payload = response.json()
                    data = payload.get("data") if isinstance(payload, dict) else None
                    records = data.get("jobs") if isinstance(data, dict) else None
                    count = len(records) if isinstance(records, list) else 0
                except (ValueError, TypeError):
                    count = 0

    print(f"HTTP status: {status}")
    print(f"Result count: {count}")
    return 0 if 200 <= status < 300 else 1


if __name__ == "__main__":
    sys.exit(main())
