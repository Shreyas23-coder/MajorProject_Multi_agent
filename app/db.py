"""SQLite helpers shared by the application and Phase 1 document index."""

from __future__ import annotations

import sqlite3

from app.config import DB_PATH


def connect_db() -> sqlite3.Connection:
    """Open the configured SQLite database and enable foreign-key checks."""
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(DB_PATH, timeout=10)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    return connection


def ensure_job_preferences_schema(connection: sqlite3.Connection) -> None:
    """Create the job-preferences table for an initialized or temporary DB."""
    connection.execute(
        """
        CREATE TABLE IF NOT EXISTS job_preferences (
            user_id INTEGER PRIMARY KEY REFERENCES users(id),
            roles_json TEXT NOT NULL DEFAULT '[]',
            keywords TEXT NOT NULL DEFAULT '',
            location TEXT NOT NULL DEFAULT '',
            level TEXT NOT NULL DEFAULT 'fresher',
            updated_at TEXT NOT NULL
        )
        """
    )


def ensure_api_usage_reservations_schema(connection: sqlite3.Connection) -> None:
    """Create short-lived provider quota reservations without recording calls."""
    connection.execute(
        """
        CREATE TABLE IF NOT EXISTS api_usage_reservations (
            reservation_id TEXT PRIMARY KEY,
            day TEXT NOT NULL,
            provider TEXT NOT NULL,
            reserved_at TEXT NOT NULL
        ) WITHOUT ROWID
        """
    )
    connection.execute(
        """CREATE INDEX IF NOT EXISTS idx_api_usage_reservations_provider_day
           ON api_usage_reservations(provider, day)"""
    )


def init_db() -> None:
    """Create the shared app and document-chunk tables if needed."""
    connection = connect_db()
    try:
        with connection:
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS schema_migrations (
                    version INTEGER PRIMARY KEY,
                    applied_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
                )
                """
            )
            connection.execute(
                "INSERT OR IGNORE INTO schema_migrations (version) VALUES (1)"
            )
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS document_chunks (
                    collection TEXT NOT NULL CHECK (
                        collection IN ('vtu_notes', 'vtu_syllabus', 'industry_trends')
                    ),
                    chunk_id TEXT NOT NULL,
                    source_file TEXT NOT NULL,
                    document TEXT NOT NULL,
                    embedding BLOB NOT NULL,
                    embedding_dimension INTEGER NOT NULL CHECK (embedding_dimension > 0),
                    metadata_json TEXT NOT NULL,
                    PRIMARY KEY (collection, chunk_id)
                ) WITHOUT ROWID
                """
            )
            connection.execute(
                """
                CREATE INDEX IF NOT EXISTS idx_document_chunks_source
                ON document_chunks (collection, source_file)
                """
            )
            connection.execute(
                "INSERT OR IGNORE INTO schema_migrations (version) VALUES (2)"
            )
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS users (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    usn TEXT UNIQUE,
                    name TEXT,
                    email TEXT UNIQUE,
                    password_hash TEXT NOT NULL,
                    role TEXT NOT NULL CHECK (role IN ('student', 'recruiter', 'admin')),
                    created_at TEXT NOT NULL
                )
                """
            )
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS students (
                    user_id INTEGER PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE,
                    semester INTEGER,
                    branch TEXT,
                    recruiter_visible INTEGER NOT NULL DEFAULT 0
                        CHECK (recruiter_visible IN (0, 1))
                )
                """
            )
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS questions (
                    id TEXT PRIMARY KEY,
                    skill TEXT NOT NULL,
                    topic TEXT,
                    difficulty TEXT NOT NULL CHECK (difficulty IN ('easy', 'medium', 'hard')),
                    question TEXT NOT NULL,
                    option_a TEXT NOT NULL,
                    option_b TEXT NOT NULL,
                    option_c TEXT NOT NULL,
                    option_d TEXT NOT NULL,
                    correct TEXT NOT NULL CHECK (correct IN ('A', 'B', 'C', 'D')),
                    explanation TEXT,
                    active INTEGER NOT NULL DEFAULT 1 CHECK (active IN (0, 1))
                )
                """
            )
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS coding_problems (
                    id TEXT PRIMARY KEY,
                    title TEXT NOT NULL,
                    statement TEXT NOT NULL,
                    starter_code TEXT NOT NULL,
                    function_name TEXT NOT NULL,
                    difficulty TEXT NOT NULL CHECK (difficulty IN ('easy', 'medium', 'hard')),
                    topic TEXT
                )
                """
            )
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS test_cases (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    problem_id TEXT NOT NULL REFERENCES coding_problems(id) ON DELETE CASCADE,
                    input_json TEXT NOT NULL,
                    expected_json TEXT NOT NULL,
                    hidden INTEGER NOT NULL DEFAULT 0 CHECK (hidden IN (0, 1))
                )
                """
            )
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS exams (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    title TEXT NOT NULL,
                    semester INTEGER,
                    duration_min INTEGER NOT NULL CHECK (duration_min > 0),
                    sections_json TEXT NOT NULL,
                    active INTEGER NOT NULL DEFAULT 1 CHECK (active IN (0, 1))
                )
                """
            )
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS attempts (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER NOT NULL REFERENCES users(id),
                    exam_id INTEGER NOT NULL REFERENCES exams(id),
                    started_at TEXT NOT NULL,
                    deadline_at TEXT NOT NULL,
                    submitted_at TEXT,
                    status TEXT NOT NULL CHECK (status IN ('in_progress', 'submitted', 'expired'))
                )
                """
            )
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS attempt_questions (
                    attempt_id INTEGER NOT NULL REFERENCES attempts(id) ON DELETE CASCADE,
                    question_id TEXT NOT NULL REFERENCES questions(id),
                    position INTEGER NOT NULL,
                    PRIMARY KEY (attempt_id, question_id),
                    UNIQUE (attempt_id, position)
                ) WITHOUT ROWID
                """
            )
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS answers (
                    attempt_id INTEGER NOT NULL,
                    question_id TEXT NOT NULL,
                    chosen TEXT CHECK (chosen IN ('A', 'B', 'C', 'D') OR chosen IS NULL),
                    is_correct INTEGER CHECK (is_correct IN (0, 1) OR is_correct IS NULL),
                    answered_at TEXT,
                    PRIMARY KEY (attempt_id, question_id),
                    FOREIGN KEY (attempt_id, question_id)
                        REFERENCES attempt_questions(attempt_id, question_id) ON DELETE CASCADE
                ) WITHOUT ROWID
                """
            )
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS code_submissions (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    attempt_id INTEGER NOT NULL REFERENCES attempts(id),
                    problem_id TEXT NOT NULL REFERENCES coding_problems(id),
                    code TEXT NOT NULL,
                    passed INTEGER,
                    total INTEGER,
                    ai_review_json TEXT,
                    score REAL,
                    submitted_at TEXT
                )
                """
            )
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS skill_scores (
                    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                    skill TEXT NOT NULL,
                    score REAL,
                    n INTEGER NOT NULL,
                    confidence TEXT NOT NULL,
                    level TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    PRIMARY KEY (user_id, skill)
                ) WITHOUT ROWID
                """
            )
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS profile_snapshots (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                    attempt_id INTEGER REFERENCES attempts(id),
                    profile_json TEXT NOT NULL,
                    created_at TEXT NOT NULL
                )
                """
            )
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS study_events (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                    ts TEXT NOT NULL,
                    query TEXT NOT NULL,
                    subject TEXT,
                    module INTEGER,
                    topic TEXT,
                    confidence TEXT,
                    validation_passed INTEGER,
                    helpful INTEGER CHECK (helpful IN (0, 1) OR helpful IS NULL),
                    final_json TEXT
                )
                """
            )
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS jobs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    source TEXT NOT NULL,
                    external_id TEXT NOT NULL,
                    title TEXT,
                    company TEXT,
                    location TEXT,
                    snippet TEXT,
                    url TEXT,
                    posted_at TEXT,
                    role_guess TEXT,
                    skill_hits_json TEXT,
                    fetched_at TEXT NOT NULL,
                    UNIQUE (source, external_id)
                )
                """
            )
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS job_cache (
                    cache_key TEXT PRIMARY KEY,
                    response_json TEXT NOT NULL,
                    fetched_at TEXT NOT NULL
                ) WITHOUT ROWID
                """
            )
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS api_usage (
                    day TEXT NOT NULL,
                    provider TEXT NOT NULL,
                    calls INTEGER NOT NULL DEFAULT 0,
                    PRIMARY KEY (day, provider)
                ) WITHOUT ROWID
                """
            )
            ensure_api_usage_reservations_schema(connection)
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS match_results (
                    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                    job_id INTEGER NOT NULL REFERENCES jobs(id) ON DELETE CASCADE,
                    fit INTEGER,
                    matched_json TEXT NOT NULL,
                    missing_json TEXT NOT NULL,
                    grp TEXT NOT NULL,
                    computed_at TEXT NOT NULL,
                    PRIMARY KEY (user_id, job_id)
                ) WITHOUT ROWID
                """
            )
            ensure_job_preferences_schema(connection)
            connection.execute(
                "CREATE INDEX IF NOT EXISTS idx_attempts_user_status ON attempts(user_id, status)"
            )
            connection.execute(
                "CREATE UNIQUE INDEX IF NOT EXISTS idx_users_email_lower ON users(lower(email)) WHERE email IS NOT NULL"
            )
            connection.execute(
                "CREATE UNIQUE INDEX IF NOT EXISTS idx_users_usn_lower ON users(lower(usn)) WHERE usn IS NOT NULL"
            )
            connection.execute(
                "CREATE INDEX IF NOT EXISTS idx_questions_skill_difficulty ON questions(skill, difficulty, active)"
            )
            connection.execute(
                "CREATE INDEX IF NOT EXISTS idx_study_events_user_ts ON study_events(user_id, ts)"
            )
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS attempt_problems (
                    attempt_id INTEGER NOT NULL REFERENCES attempts(id) ON DELETE CASCADE,
                    problem_id TEXT NOT NULL REFERENCES coding_problems(id),
                    position INTEGER NOT NULL,
                    PRIMARY KEY (attempt_id, problem_id),
                    UNIQUE (attempt_id, position)
                ) WITHOUT ROWID
                """
            )
            connection.execute(
                "INSERT OR IGNORE INTO schema_migrations (version) VALUES (3)"
            )
            connection.execute(
                "INSERT OR IGNORE INTO schema_migrations (version) VALUES (4)"
            )
            exam_columns = {
                row["name"]
                for row in connection.execute("PRAGMA table_info(exams)").fetchall()
            }
            if "available_on" not in exam_columns:
                connection.execute("ALTER TABLE exams ADD COLUMN available_on TEXT")
            connection.execute(
                "INSERT OR IGNORE INTO schema_migrations (version) VALUES (5)"
            )
    finally:
        connection.close()


def check_db() -> None:
    """Raise an SQLite error if the database cannot answer a basic query."""
    connection = connect_db()
    try:
        connection.execute("SELECT 1").fetchone()
    finally:
        connection.close()
