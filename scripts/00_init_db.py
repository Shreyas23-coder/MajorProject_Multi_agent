"""Initialize the project's local SQLite database."""

from __future__ import annotations

import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from app.db import DB_PATH, init_db


if __name__ == "__main__":
    init_db()
    print(f"Initialized the local database: {DB_PATH}")
