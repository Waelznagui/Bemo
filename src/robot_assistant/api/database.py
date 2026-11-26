"""SQLite database setup and connection factory."""
import sqlite3
from pathlib import Path

from robot_assistant.paths import DB_PATH


def get_connection() -> sqlite3.Connection:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")   # Better concurrent write performance
    return conn


def init_db() -> None:
    """Create all tables on first run. Safe to call multiple times."""
    with get_connection() as conn:
        conn.executescript("""
            CREATE TABLE IF NOT EXISTS subjects (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT UNIQUE NOT NULL,
                color TEXT NOT NULL DEFAULT '#3b82f6',
                total_seconds REAL NOT NULL DEFAULT 0
            );

            CREATE TABLE IF NOT EXISTS study_sessions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                subject_name TEXT NOT NULL,
                start_time TEXT NOT NULL,
                end_time TEXT,
                duration_seconds REAL NOT NULL DEFAULT 0,
                breaks_taken INTEGER NOT NULL DEFAULT 0,
                avg_fatigue_score REAL NOT NULL DEFAULT 0,
                avg_concentration REAL NOT NULL DEFAULT 0
            );

            CREATE TABLE IF NOT EXISTS fatigue_events (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                session_id INTEGER REFERENCES study_sessions(id) ON DELETE CASCADE,
                timestamp TEXT NOT NULL,
                level TEXT NOT NULL,
                score REAL NOT NULL DEFAULT 0
            );

            CREATE TABLE IF NOT EXISTS rag_documents (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                filename TEXT NOT NULL,
                size INTEGER NOT NULL DEFAULT 0,
                upload_date TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS schedule_events (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                subject_name TEXT,
                start_time TEXT NOT NULL,
                end_time TEXT NOT NULL,
                color TEXT NOT NULL DEFAULT '#3b82f6',
                notes TEXT NOT NULL DEFAULT ''
            );
        """)

        # ── Safe migrations for existing databases ───────────────────
        # These will fail silently if columns already exist.
        migrations = [
            "ALTER TABLE study_sessions ADD COLUMN avg_concentration REAL NOT NULL DEFAULT 0",
        ]
        for sql in migrations:
            try:
                conn.execute(sql)
            except Exception:
                pass  # Column already exists

        conn.commit()
