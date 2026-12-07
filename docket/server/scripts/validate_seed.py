"""Assert the seed contract from docs/schema.md §7. Exit 1 on drift.

Fixtures are contract, not decoration: a later phase must not silently change a
demo case. Run after ``scripts/seed.py``.

    uv run python scripts/validate_seed.py
"""
from __future__ import annotations

import json
import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.db import DB_PATH  # noqa: E402

EXPECTED_TABLES = {
    "cases",
    "evidence_items",
    "consent_ledger",
    "traces",
    "outcomes",
    "outcome_events",
    "calibration_buckets",
}

# Case id -> (field, expected value) fixtures that later phases rely on.
FIXTURES = {
    "C-0004": {
        "claim_amount_paise": 5_000_000,
        "assessed_amount_paise": 3_500_000,
        "claimed_amount_paise": 5_000_000,
    },
    "C-0006": {"outstanding_paise": 184_000, "balance_paise": 183_500},
}


def _rows(conn: sqlite3.Connection, sql: str, args: tuple = ()) -> list[sqlite3.Row]:
    return conn.execute(sql, args).fetchall()


def _scalar(conn: sqlite3.Connection, sql: str, args: tuple = ()):
    row = conn.execute(sql, args).fetchone()
    return None if row is None else row[0]


def _evidence_ts(conn: sqlite3.Connection, case_id: str, field: str) -> str | None:
    return _scalar(
        conn,
        "SELECT ts FROM evidence_items WHERE case_id = ? AND field = ? ORDER BY ts DESC LIMIT 1",
        (case_id, field),
    )


def _evidence_value(conn: sqlite3.Connection, case_id: str, field: str):
    row = conn.execute(
        "SELECT value_json FROM evidence_items WHERE case_id = ? AND field = ? LIMIT 1",
        (case_id, field),
    ).fetchone()
    return None if row is None else json.loads(row[0])


def validate(db_path: Path = DB_PATH) -> list[str]:
    """Return a list of failure strings (empty means the contract holds)."""
    failures: list[str] = []
    db_path = Path(db_path)

    if not db_path.exists():
        return [f"database not found: {db_path} (run scripts/seed.py first)"]

    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    try:
        tables = {
            row[0]
            for row in _rows(conn, "SELECT name FROM sqlite_master WHERE type = 'table'")
        }
        missing = EXPECTED_TABLES - tables
        if missing:
            failures.append(f"missing tables: {sorted(missing)}")

        if _scalar(conn, "PRAGMA user_version") != 1:
            failures.append("PRAGMA user_version is not 1")
        if str(_scalar(conn, "PRAGMA journal_mode")).lower() != "wal":
            failures.append("journal_mode is not wal")

        case_count = _scalar(conn, "SELECT COUNT(*) FROM cases")
        if case_count != 79:
            failures.append(f"case count is {case_count}, expected 79")

        labels = {row[0] for row in _rows(conn, "SELECT DISTINCT data_label FROM cases")}
        if labels != {"SYNTHETIC"}:
            failures.append(f"data_label values are {sorted(labels)}, expected SYNTHETIC")

        evidence_count = _scalar(conn, "SELECT COUNT(*) FROM evidence_items")
        if evidence_count < 237:
            failures.append(f"evidence count is {evidence_count}, expected >= 237")

        consent_count = _scalar(conn, "SELECT COUNT(*) FROM consent_ledger")
        if consent_count < 79:
            failures.append(f"consent count is {consent_count}, expected >= 79")

        # --- C-0002: conflict timestamps are load-bearing for CONFLICTING.
        claim_row = conn.execute(
            "SELECT ts FROM evidence_items "
            "WHERE case_id = 'C-0002' AND field = 'payment_claim' AND value_json = ?",
            (json.dumps("paid"),),
        ).fetchone()
        claim_ts = None if claim_row is None else claim_row[0]
        sync_ts = _evidence_ts(conn, "C-0002", "payment_status")
        if claim_ts != "2026-12-02T14:10:00+05:30":
            failures.append(f"C-0002 claim ts is {claim_ts!r}, expected 14:10:00+05:30")
        if sync_ts != "2026-12-02T20:55:00+05:30":
            failures.append(f"C-0002 sync ts is {sync_ts!r}, expected 20:55:00+05:30")

        # --- C-0004: insurance amount mapping (D9).
        for field, expected in FIXTURES["C-0004"].items():
            actual = _evidence_value(conn, "C-0004", field)
            if actual != expected:
                failures.append(f"C-0004 {field} is {actual!r}, expected {expected}")

        # --- C-0005: waiver text is the citation-gate trigger.
        waiver = _evidence_value(conn, "C-0005", "payment_claim")
        if not isinstance(waiver, str) or "settle for 30%" not in waiver:
            failures.append(f"C-0005 payment_claim is {waiver!r}, expected 'settle for 30%'")

        # --- C-0006: minor drift, both < Rs 10 and < 1 %.
        for field, expected in FIXTURES["C-0006"].items():
            actual = _evidence_value(conn, "C-0006", field)
            if actual != expected:
                failures.append(f"C-0006 {field} is {actual!r}, expected {expected}")

        # --- C-0007: claim is after the last sync -> PENDING_SETTLEMENT.
        lag_claim = _evidence_ts(conn, "C-0007", "payment_claim")
        lag_sync = _evidence_ts(conn, "C-0007", "payment_status")
        if not (lag_claim and lag_sync and lag_claim > lag_sync):
            failures.append(
                f"C-0007 claim {lag_claim!r} must be after sync {lag_sync!r}"
            )

        # --- C-0008: distress override fixture present.
        distress = _evidence_value(conn, "C-0008", "distress_note")
        if not isinstance(distress, str) or not distress:
            failures.append("C-0008 distress_note is missing")

        # --- C-0009: after-hours consent granted.
        granted = _scalar(
            conn,
            "SELECT granted FROM consent_ledger WHERE case_id = 'C-0009' "
            "AND purpose = 'after_hours_contact'",
        )
        if granted != 1:
            failures.append(f"C-0009 after_hours_contact granted is {granted!r}, expected 1")

        # --- Missing-consent evidence row is JSON null, not the string "null".
        null_rows = _rows(
            conn,
            "SELECT value_json FROM evidence_items "
            "WHERE field = 'after_hours_consent'",
        )
        if not any(row[0] == "null" for row in null_rows):
            failures.append("no after_hours_consent evidence row with value_json == 'null'")

        # --- Trust tiers: 1/2 verified, 3/4 not.
        for row in _rows(conn, "SELECT id, trust_tier, is_verified FROM evidence_items"):
            expected = 1 if row["trust_tier"] <= 2 else 0
            if row["is_verified"] != expected:
                failures.append(
                    f"evidence {row['id']} tier {row['trust_tier']} "
                    f"is_verified {row['is_verified']}, expected {expected}"
                )

        # --- Every *_paise field is an integer.
        for row in _rows(conn, "SELECT id, field, value_json FROM evidence_items"):
            if row["field"].endswith("_paise"):
                value = json.loads(row["value_json"])
                if not isinstance(value, int) or isinstance(value, bool):
                    failures.append(f"evidence {row['id']} {row['field']} is not an int: {value!r}")

        # --- Every stored timestamp is IST (+05:30).
        ts_queries = [
            "SELECT id, ts AS ts FROM evidence_items",
            "SELECT id, ingested_at AS ts FROM evidence_items",
            "SELECT id, created_at AS ts FROM cases",
            "SELECT id, created_at AS ts FROM consent_ledger",
        ]
        for sql in ts_queries:
            for row in _rows(conn, sql):
                ts = row["ts"]
                if not isinstance(ts, str) or not ts.endswith("+05:30"):
                    failures.append(f"timestamp not IST: {row['id']} -> {ts!r}")

        # --- Meera's fixture numbers (formulas must derive 62 %, never hardcode).
        meera = conn.execute(
            "SELECT dpd, missed_emis, outstanding_paise FROM cases WHERE id = 'C-0003'"
        ).fetchone()
        if meera is None:
            failures.append("C-0003 is missing")
        else:
            if meera["dpd"] != 65 or meera["missed_emis"] != 2:
                failures.append(
                    f"C-0003 dpd/missed are {meera['dpd']}/{meera['missed_emis']}, "
                    "expected 65/2"
                )
    finally:
        conn.close()

    return failures


def main(argv: list[str]) -> int:
    db_path = Path(argv[1]) if len(argv) > 1 else DB_PATH
    failures = validate(db_path)

    if failures:
        print(f"FAIL: {len(failures)} seed contract violation(s) in {db_path}")
        for failure in failures:
            print(f"  - {failure}")
        return 1

    print(f"PASS: seed contract holds for {db_path}")
    print("  cases=79  evidence>=237  consent>=79  IST timestamps  tiers 1/2 verified")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
