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
JOB_CACHE_HOURS = int(os.environ.get("JOB_CACHE_HOURS", "24"))
INDUSTRY_FALLBACK = os.environ.get("INDUSTRY_FALLBACK", "opt_in").strip().casefold()
