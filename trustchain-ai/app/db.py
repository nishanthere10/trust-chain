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


def get_conn(db_path: Path = DB_PATH) -> sqlite3.Connection:
    """Open a connection with row_factory + PRAGMAs.

    One connection per request. Callers own closing it (Phase 4 wires this
    into a FastAPI dependency).
    """
    conn = sqlite3.connect(db_path, timeout=5.0)
    conn.row_factory = sqlite3.Row
    for pragma in PRAGMAS:
        conn.execute(pragma)
    return conn


def init_db(db_path: Path = DB_PATH) -> None:
    """Create the parent dir and apply schema.sql idempotently.

    Safe to call on every startup: every statement is CREATE ... IF NOT EXISTS.
    """
    db_path = Path(db_path)
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = get_conn(db_path)
    try:
        conn.executescript(SCHEMA_PATH.read_text(encoding="utf-8"))
        conn.commit()
    finally:
        conn.close()
