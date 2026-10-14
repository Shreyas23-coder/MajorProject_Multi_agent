"""Create a recruiter login interactively without storing credentials in code."""

from __future__ import annotations

import getpass
import sqlite3
import sys
from datetime import UTC, datetime
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

import bcrypt

from app.db import connect_db, init_db


def main() -> int:
    name = input("Recruiter name: ").strip()
    email = input("Recruiter email: ").strip().lower()
    password = getpass.getpass("Recruiter password (at least 10 characters): ")
    confirm = getpass.getpass("Re-enter password: ")
    if not name or "@" not in email:
        print("A name and valid email are required.", file=sys.stderr)
        return 1
    if len(password) < 10 or len(password.encode("utf-8")) > 72:
        print("Password must be 10 to 72 UTF-8 bytes.", file=sys.stderr)
        return 1
    if password != confirm:
        print("The passwords do not match.", file=sys.stderr)
        return 1

    init_db()
    password_hash = bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt(rounds=12)).decode("ascii")
    connection = connect_db()
    try:
        with connection:
            connection.execute(
                "INSERT INTO users (name, email, password_hash, role, created_at) VALUES (?, ?, ?, 'recruiter', ?)",
                (name, email, password_hash, datetime.now(UTC).isoformat()),
            )
    except sqlite3.IntegrityError:
        print("That email is already registered.", file=sys.stderr)
        return 1
    finally:
        connection.close()
    print("Recruiter account created. The password was not written to a file.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
