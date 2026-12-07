"""Phase 1 smoke tests: schema applies, seed matches the contract."""
from __future__ import annotations

import sqlite3
from pathlib import Path

from app.db import get_conn, init_db
from scripts.seed import seed
from scripts.validate_seed import validate

EXPECTED_TABLES = {
    "cases",
    "evidence_items",
    "consent_ledger",
    "traces",
    "outcomes",
    "outcome_events",
    "calibration_buckets",
}


def test_db_init_creates_six_tables(tmp_path: Path) -> None:
    db_path = tmp_path / "init.db"
    init_db(db_path)

    conn = get_conn(db_path)
    try:
        tables = {
            row[0]
            for row in conn.execute(
                "SELECT name FROM sqlite_master WHERE type = 'table'"
            )
        }
        assert EXPECTED_TABLES <= tables
        assert conn.execute("PRAGMA user_version").fetchone()[0] == 1
        assert str(conn.execute("PRAGMA journal_mode").fetchone()[0]).lower() == "wal"
        assert conn.execute("SELECT COUNT(*) FROM cases").fetchone()[0] == 0
    finally:
        conn.close()

    # Idempotent: a second call must not raise.
    init_db(db_path)


def test_seed_counts_and_contract(tmp_path: Path) -> None:
    db_path = tmp_path / "seed.db"
    counts = seed(db_path)

    assert counts["cases"] == 79
    assert counts["evidence"] >= 237
    assert counts["consent"] >= 79
    assert validate(db_path) == []

    conn = sqlite3.connect(db_path)
    try:
        demo_ids = {
            row[0]
            for row in conn.execute(
                "SELECT id FROM cases WHERE id BETWEEN 'C-0001' AND 'C-0009'"
            )
        }
    finally:
        conn.close()

    assert len(demo_ids) == 9
