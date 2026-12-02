"""SQLite connection management. No ORM. One file DB, WAL mode."""
from __future__ import annotations

import sqlite3
from pathlib import Path

DB_PATH = Path("data/trustchain.db")
SCHEMA_PATH = Path(__file__).parent / "schema.sql"

PRAGMAS = [
    "PRAGMA journal_mode = WAL;",
    "PRAGMA foreign_keys = ON;",
    "PRAGMA synchronous = NORMAL;",
    "PRAGMA busy_timeout = 5000;",
    "PRAGMA user_version = 1;",
]


def get_conn(db_path: Path | None = None) -> sqlite3.Connection:
    """Open a connection with row_factory + PRAGMAs.

    ``DB_PATH`` is read at call time so tests can monkeypatch it. One
    connection per request; callers own closing it.
    """
    path = DB_PATH if db_path is None else Path(db_path)
    # FastAPI may create the dependency in a worker thread and run an async
    # route on the event-loop thread. One connection per request, never shared
    # across requests, so disabling the same-thread guard is safe here.
    conn = sqlite3.connect(path, timeout=5.0, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    for pragma in PRAGMAS:
        conn.execute(pragma)
    return conn


def init_db(db_path: Path | None = None) -> None:
    """Create the parent dir and apply schema.sql idempotently.

    Safe to call on every startup: every statement is CREATE ... IF NOT EXISTS.
    """
    path = DB_PATH if db_path is None else Path(db_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = get_conn(path)
    try:
        conn.executescript(SCHEMA_PATH.read_text(encoding="utf-8"))
        migrations = (
            ("promoted_evals", "evaluated_at", "TEXT"),
            ("calibration_buckets", "pack_id", "TEXT"),
            ("agent_steps", "run_seq", "INTEGER"),
            ("agent_steps", "run_prev_hash", "TEXT"),
            ("failure_lessons", "status", "TEXT NOT NULL DEFAULT 'active'"),
        )
        for table, col, col_def in migrations:
            cols = {row["name"] for row in conn.execute(f"PRAGMA table_info({table})").fetchall()}
            if cols and col not in cols:
                conn.execute(f"ALTER TABLE {table} ADD COLUMN {col} {col_def}")
        conn.commit()
    finally:
        conn.close()


def begin_immediate(conn: sqlite3.Connection) -> None:
    """Start an IMMEDIATE transaction; roll back any open one first.

    Used by trace/outcomes to serialize concurrent appends.
    """
    if conn.in_transaction:
        conn.rollback()
    conn.execute("BEGIN IMMEDIATE")
