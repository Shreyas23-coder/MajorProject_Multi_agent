"""Application configuration loaded from the project-local .env file."""

import os
from pathlib import Path

from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parents[1]
load_dotenv(PROJECT_ROOT / ".env")

DB_PATH = Path(os.environ.get("DB_PATH", "app.db"))
if not DB_PATH.is_absolute():
    DB_PATH = PROJECT_ROOT / DB_PATH

OLLAMA_HOST = os.environ.get("OLLAMA_HOST", "http://localhost:11434")
OLLAMA_MODEL = os.environ.get("OLLAMA_MODEL", "qwen2.5:7b-instruct")
EMBED_MODEL = os.environ.get("EMBED_MODEL", "bge-m3")
SESSION_SECRET = os.environ.get("SESSION_SECRET", "")
ADZUNA_APP_ID = os.environ.get("ADZUNA_APP_ID", "")
ADZUNA_APP_KEY = os.environ.get("ADZUNA_APP_KEY", "")
ADZUNA_DAILY_CAP = int(os.environ.get("ADZUNA_DAILY_CAP", "200"))
JSEARCH_API_ROOT = "https://api.openwebninja.com/jsearch"
JSEARCH_COUNTRY = "in"
JSEARCH_DAILY_CAP = int(os.environ.get("JSEARCH_DAILY_CAP", "6"))
JSEARCH_MONTHLY_CAP = int(os.environ.get("JSEARCH_MONTHLY_CAP", "180"))
JOB_CACHE_HOURS = int(os.environ.get("JOB_CACHE_HOURS", "24"))
JOB_FIT_TARGET = float(os.environ.get("JOB_FIT_TARGET", "80"))
JOB_FRESH_DAYS = int(os.environ.get("JOB_FRESH_DAYS", "7"))
JOB_MAX_AGE_DAYS = int(os.environ.get("JOB_MAX_AGE_DAYS", "15"))
JOB_FRESH_SLOTS = int(os.environ.get("JOB_FRESH_SLOTS", "5"))
JOB_RECENT_SLOTS = int(os.environ.get("JOB_RECENT_SLOTS", "5"))
JOB_MAX_TOTAL = int(os.environ.get("JOB_MAX_TOTAL", "15"))
JOB_MAX_PER_COMPANY = int(os.environ.get("JOB_MAX_PER_COMPANY", "2"))
JOB_MAX_RESULTS = int(os.environ.get("JOB_MAX_RESULTS", "10"))
JOB_MIN_RESULTS = int(os.environ.get("JOB_MIN_RESULTS", "10"))
JOB_MAX_EXTRA_PAGES = int(os.environ.get("JOB_MAX_EXTRA_PAGES", "2"))
JOB_MAX_REQUESTS_PER_CLICK = int(os.environ.get("JOB_MAX_REQUESTS_PER_CLICK", "6"))
JOB_ALLOW_OLDER_FALLBACK = os.environ.get("JOB_ALLOW_OLDER_FALLBACK", "0").strip().casefold() in {"1", "true", "yes", "on"}
JOB_DEFAULT_SOURCE_MODE = os.environ.get("JOB_DEFAULT_SOURCE_MODE", "all").strip().casefold()
if JOB_DEFAULT_SOURCE_MODE not in {"credible", "all"}:
    JOB_DEFAULT_SOURCE_MODE = "all"
JOB_PAGES_PER_ROLE = int(os.environ.get("JOB_PAGES_PER_ROLE", "1"))
JSEARCH_PAGE_COST_FACTOR = int(os.environ.get("JSEARCH_PAGE_COST_FACTOR", "1"))
INDUSTRY_FALLBACK = os.environ.get("INDUSTRY_FALLBACK", "opt_in").strip().casefold()


def normalize_jsearch_api_key(value: str | None) -> str:
    """Trim a key and remove one matching pair of straight quotes, if present."""
    normalized = (value or "").strip()
    if len(normalized) >= 2 and normalized[0] == normalized[-1] and normalized[0] in ("'", '"'):
        normalized = normalized[1:-1].strip()
    return normalized


def get_jsearch_api_key() -> str:
    """Read the dotenv-loaded environment value without logging it."""
    return normalize_jsearch_api_key(os.environ.get("JSEARCH_API_KEY", ""))
