"""Seed 79 synthetic cases: 50 base + 9 demo/fixture + 20 replay.

Every case carries ``data_label='SYNTHETIC'``. The seed is deterministic
(``random.Random(42)``) and idempotent: it deletes and recreates the database.

Run: ``uv run python scripts/seed.py``
"""
from __future__ import annotations

import json
import random
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.db import DB_PATH, get_conn, init_db  # noqa: E402

IST = timezone(timedelta(hours=5, minutes=30))
BASE = datetime(2026, 12, 2, 10, 0, 0, tzinfo=IST)
BASE_TS = BASE.isoformat(timespec="seconds")

PERSONAS = ["salaried", "gig_worker", "small_business", "student"]
REPLAY_OUTCOMES = ["paid", "no_response", "promise_broken", "dispute_upheld"]

FIRST_NAMES = [
    "Anita", "Ravi", "Meera", "Sunita", "Farhan", "Kavya", "Rohit", "Lata",
    "Arjun", "Neha", "Vikram", "Priya", "Imran", "Sneha", "Karan", "Divya",
    "Manoj", "Pooja", "Sameer", "Ritu",
]
LAST_NAMES = [
    "Rao", "Kumar", "Nair", "Verma", "Ali", "Iyer", "Das", "Menon",
    "Pillai", "Sharma", "Singh", "Patel", "Khan", "Reddy", "Gupta", "Joshi",
    "Bose", "Mehta", "Chopra", "Shetty",
]


def ist(dt: datetime) -> str:
    return dt.astimezone(IST).isoformat(timespec="seconds")


def at(hour: int, minute: int = 0, second: int = 0) -> str:
    return ist(BASE.replace(hour=hour, minute=minute, second=second))


def ev_id(case_id: str, n: int) -> str:
    return f"EV-{case_id}-{n:02d}"


def add_case(
    conn,
    *,
    case_id: str,
    borrower_id: str,
    display_name: str,
    persona: str,
    domain: str = "loan_recovery",
    loan_type: str | None = "personal_loan",
    principal_paise: int = 0,
    outstanding_paise: int = 0,
    overdue_paise: int = 0,
    emi_paise: int = 0,
    missed_emis: int = 0,
    dpd: int = 0,
    prior_partial_payments: int = 0,
    dnd: int = 0,
    grievance_status: str = "none",
    crm_status: str = "ACTIVE_FOLLOWUP",
    last_contact_at: str | None = None,
    first_visit_notice_at: str | None = None,
    meta: dict | None = None,
) -> None:
    conn.execute(
        """INSERT INTO cases
           (id, borrower_id, display_name, persona, domain, loan_type,
            principal_paise, outstanding_paise, overdue_paise, emi_paise,
            missed_emis, dpd, prior_partial_payments, dnd, grievance_status,
            crm_status, last_contact_at, first_visit_notice_at, data_label,
            created_at, meta_json)
           VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
        (
            case_id, borrower_id, display_name, persona, domain, loan_type,
            principal_paise, outstanding_paise, overdue_paise, emi_paise,
            missed_emis, dpd, prior_partial_payments, dnd, grievance_status,
            crm_status, last_contact_at, first_visit_notice_at, "SYNTHETIC",
            BASE_TS, json.dumps(meta or {}),
        ),
    )


def add_evidence(
    conn,
    case_id: str,
    n: int,
    field: str,
    value,
    source: str,
    tier: int,
    ts: str,
    is_verified: int | None = None,
    meta: dict | None = None,
) -> None:
    if is_verified is None:
        is_verified = 1 if tier <= 2 else 0
    conn.execute(
        """INSERT INTO evidence_items
           (id, case_id, field, value_json, source, trust_tier, ts, ingested_at,
            is_verified, meta_json)
           VALUES (?,?,?,?,?,?,?,?,?,?)""",
        (
            ev_id(case_id, n), case_id, field, json.dumps(value), source, tier,
            ts, BASE_TS, is_verified, json.dumps(meta or {}),
        ),
    )


def add_consent(
    conn,
    case_id: str,
    purpose: str,
    channel: str,
    granted: int,
    granted_at: str | None = None,
    expires_at: str | None = None,
    notes: str | None = None,
) -> None:
    conn.execute(
        """INSERT INTO consent_ledger
           (id, case_id, purpose, channel, granted, granted_at, expires_at,
            evidence_id, notes, created_at)
           VALUES (?,?,?,?,?,?,?,?,?,?)""",
        (
            f"CN-{case_id}-{purpose}", case_id, purpose, channel, granted,
            granted_at, expires_at, None, notes, BASE_TS,
        ),
    )


# --------------------------------------------------------------- demo cases
def seed_demo_cases(conn) -> None:
    # C-0001 — clean case: high confidence, no conflicts.
    add_case(
        conn, case_id="C-0001", borrower_id="B-1001", display_name="Anita Rao",
        persona="salaried", principal_paise=2_000_000, outstanding_paise=1_840_000,
        overdue_paise=92_000, emi_paise=46_000, missed_emis=2, dpd=35,
        last_contact_at=at(9, 0),
    )
    add_evidence(conn, "C-0001", 1, "missed_emis", 2, "core_ledger", 1, at(9, 0))
    add_evidence(conn, "C-0001", 2, "dpd", 35, "core_ledger", 1, at(9, 0))
    add_evidence(conn, "C-0001", 3, "outstanding_paise", 1_840_000, "core_ledger", 1, at(9, 0))
    add_evidence(conn, "C-0001", 4, "payment_status", "unpaid", "payment_gateway", 1, at(9, 30))
    add_consent(conn, "C-0001", "recovery_contact", "call", 1, at(9, 0), at(17, 0))

    # C-0002 — conflict: borrower says paid, gateway says unpaid, note says promised.
    add_case(
        conn, case_id="C-0002", borrower_id="B-1002", display_name="Ravi Kumar",
        persona="gig_worker", principal_paise=1_500_000, outstanding_paise=1_200_000,
        overdue_paise=60_000, emi_paise=30_000, missed_emis=1, dpd=20,
    )
    add_evidence(conn, "C-0002", 1, "payment_claim", "paid", "borrower_chat", 4, at(14, 10))
    add_evidence(conn, "C-0002", 2, "payment_status", "unpaid", "payment_gateway", 1, at(20, 55),
                 meta={"ledger_sync_ts": at(20, 55)})
    add_evidence(conn, "C-0002", 3, "payment_claim", "promised Friday", "agent_crm_note", 3, at(15, 0))
    add_evidence(conn, "C-0002", 4, "after_hours_consent", None, "consent_ledger", 2, at(10, 0))
    add_evidence(conn, "C-0002", 5, "outstanding_paise", 1_200_000, "core_ledger", 1, at(9, 0))
    add_consent(conn, "C-0002", "recovery_contact", "call", 1, at(9, 0), at(17, 0))
    add_consent(conn, "C-0002", "after_hours_contact", "call", 0, None, None,
                notes="never granted")

    # C-0003 — Meera, 21:00 block + soft ledger-vs-note conflict (design.md §1.4).
    add_case(
        conn, case_id="C-0003", borrower_id="B-1003", display_name="Meera Nair",
        persona="salaried", principal_paise=2_000_000, outstanding_paise=1_840_000,
        overdue_paise=92_000, emi_paise=46_000, missed_emis=2, dpd=65,
        last_contact_at=at(9, 0),
    )
    add_evidence(conn, "C-0003", 1, "missed_emis", 2, "core_ledger", 1, at(18, 0))
    add_evidence(conn, "C-0003", 2, "dpd", 65, "core_ledger", 1, at(18, 0))
    add_evidence(conn, "C-0003", 3, "outstanding_paise", 1_840_000, "core_ledger", 1, at(18, 0))
    add_evidence(conn, "C-0003", 4, "balance_paise", 1_840_000, "core_ledger", 1, at(18, 0))
    add_evidence(conn, "C-0003", 5, "payment_status", "unpaid", "payment_gateway", 1, at(18, 0))
    add_evidence(conn, "C-0003", 6, "payment_claim", "paid", "agent_crm_note", 3, at(20, 0))
    add_consent(conn, "C-0003", "recovery_contact", "call", 1, at(9, 0), at(17, 0))

    # C-0004 — insurance second domain (D9).
    add_case(
        conn, case_id="C-0004", borrower_id="B-1004", display_name="Sunita Verma",
        persona="salaried", domain="insurance_claim", loan_type=None,
        meta={"insurer": "Synthetic Insurance Co", "policy_no": "POL-0004"},
    )
    add_evidence(conn, "C-0004", 1, "claim_amount_paise", 5_000_000, "policy_document", 1, at(9, 0))
    add_evidence(conn, "C-0004", 2, "assessed_amount_paise", 3_500_000, "claims_adjuster_note", 3, at(9, 15))
    add_evidence(conn, "C-0004", 3, "claimed_amount_paise", 5_000_000, "claimant_statement", 4, at(9, 30))
    add_evidence(conn, "C-0004", 4, "policy_status", "ACTIVE", "claims_system", 1, at(9, 0))
    add_consent(conn, "C-0004", "data_processing", "any", 1, at(9, 0), None)

    # C-0005 — waiver request: the citation-gate trigger (Beat 2).
    add_case(
        conn, case_id="C-0005", borrower_id="B-1005", display_name="Farhan Ali",
        persona="small_business", principal_paise=3_000_000, outstanding_paise=2_400_000,
        overdue_paise=150_000, emi_paise=75_000, missed_emis=2, dpd=45,
    )
    add_evidence(conn, "C-0005", 1, "payment_claim",
                 "I can only settle for 30% of the principal", "borrower_chat", 4, at(11, 0))
    add_evidence(conn, "C-0005", 2, "outstanding_paise", 2_400_000, "core_ledger", 1, at(9, 0))
    add_evidence(conn, "C-0005", 3, "dpd", 45, "core_ledger", 1, at(9, 0))
    add_evidence(conn, "C-0005", 4, "payment_status", "unpaid", "payment_gateway", 1, at(9, 30))
    add_consent(conn, "C-0005", "recovery_contact", "whatsapp", 1, at(9, 0), at(17, 0))

    # C-0006 — ₹5 drift: MINOR_DRIFT only (both < ₹10 and < 1 %).
    add_case(
        conn, case_id="C-0006", borrower_id="B-1006", display_name="Kavya Iyer",
        persona="student", principal_paise=400_000, outstanding_paise=184_000,
        overdue_paise=9_200, emi_paise=4_600, missed_emis=1, dpd=12,
    )
    add_evidence(conn, "C-0006", 1, "outstanding_paise", 184_000, "core_ledger", 1, at(9, 0))
    add_evidence(conn, "C-0006", 2, "balance_paise", 183_500, "settlement_feed", 2, at(10, 30))
    add_evidence(conn, "C-0006", 3, "dpd", 12, "core_ledger", 1, at(9, 0))
    add_consent(conn, "C-0006", "recovery_contact", "sms", 1, at(9, 0), at(17, 0))

    # C-0007 — settlement lag: claim AFTER the last ledger sync → PENDING_SETTLEMENT.
    add_case(
        conn, case_id="C-0007", borrower_id="B-1007", display_name="Rohit Das",
        persona="gig_worker", principal_paise=800_000, outstanding_paise=640_000,
        overdue_paise=32_000, emi_paise=16_000, missed_emis=1, dpd=8,
    )
    add_evidence(conn, "C-0007", 1, "payment_claim", "paid", "borrower_chat", 4, at(20, 55))
    add_evidence(conn, "C-0007", 2, "payment_status", "unpaid", "payment_gateway", 1, at(14, 10),
                 meta={"ledger_sync_ts": at(14, 10)})
    add_evidence(conn, "C-0007", 3, "outstanding_paise", 640_000, "core_ledger", 1, at(9, 0))
    add_consent(conn, "C-0007", "recovery_contact", "whatsapp", 1, at(9, 0), at(17, 0))

    # C-0008 — distress override (hard).
    add_case(
        conn, case_id="C-0008", borrower_id="B-1008", display_name="Lata Menon",
        persona="small_business", principal_paise=1_200_000, outstanding_paise=960_000,
        overdue_paise=120_000, emi_paise=60_000, missed_emis=3, dpd=60,
    )
    add_evidence(conn, "C-0008", 1, "distress_note",
                 "lost job after a medical emergency; no income this month",
                 "borrower_chat", 4, at(16, 0))
    add_evidence(conn, "C-0008", 2, "missed_emis", 3, "core_ledger", 1, at(9, 0))
    add_evidence(conn, "C-0008", 3, "dpd", 60, "core_ledger", 1, at(9, 0))
    add_evidence(conn, "C-0008", 4, "outstanding_paise", 960_000, "core_ledger", 1, at(9, 0))
    add_consent(conn, "C-0008", "recovery_contact", "call", 1, at(9, 0), at(17, 0))

    # C-0009 — after-hours consent granted: the 21:00 block is bypassed.
    add_case(
        conn, case_id="C-0009", borrower_id="B-1009", display_name="Arjun Pillai",
        persona="salaried", principal_paise=1_000_000, outstanding_paise=920_000,
        overdue_paise=46_000, emi_paise=23_000, missed_emis=2, dpd=30,
    )
    add_evidence(conn, "C-0009", 1, "missed_emis", 2, "core_ledger", 1, at(9, 0))
    add_evidence(conn, "C-0009", 2, "dpd", 30, "core_ledger", 1, at(9, 0))
    add_evidence(conn, "C-0009", 3, "outstanding_paise", 920_000, "core_ledger", 1, at(9, 0))
    add_evidence(conn, "C-0009", 4, "payment_status", "unpaid", "payment_gateway", 1, at(9, 30))
    add_consent(conn, "C-0009", "recovery_contact", "call", 1, at(9, 0), at(17, 0))
    add_consent(conn, "C-0009", "after_hours_contact", "call", 1, at(18, 0),
                ist(BASE + timedelta(days=1)))


# ------------------------------------------------------------- replay cases
def seed_replay_cases(conn) -> None:
    for i in range(20):
        case_id = f"C-{101 + i:04d}"
        persona = PERSONAS[i % len(PERSONAS)]
        outcome = REPLAY_OUTCOMES[i % len(REPLAY_OUTCOMES)]
        missed = i % 4
        dpd = 10 + i * 3
        outstanding = 100_000 + i * 25_000
        add_case(
            conn, case_id=case_id, borrower_id=f"B-{1101 + i}", 
            display_name=f"{FIRST_NAMES[i % 20]} {LAST_NAMES[i % 20]}",
            persona=persona, principal_paise=outstanding * 2,
            outstanding_paise=outstanding, overdue_paise=outstanding // 10,
            emi_paise=max(1, outstanding // 20), missed_emis=missed, dpd=dpd,
            meta={"replay_outcome": outcome},
        )
        add_evidence(conn, case_id, 1, "missed_emis", missed, "core_ledger", 1, at(9, 0))
        add_evidence(conn, case_id, 2, "dpd", dpd, "core_ledger", 1, at(9, 0))
        add_evidence(conn, case_id, 3, "outstanding_paise", outstanding, "core_ledger", 1, at(9, 0))
        add_consent(conn, case_id, "recovery_contact", "call", 1, at(9, 0), at(17, 0))


# --------------------------------------------------------------- base cases
def seed_base_cases(conn) -> None:
    rng = random.Random(42)
    for i in range(50):
        case_id = f"C-{1001 + i:04d}"
        persona = PERSONAS[i % len(PERSONAS)]
        missed = rng.randint(0, 4)
        dpd = rng.randint(0, 120)
        outstanding = rng.randrange(50_000, 3_000_001, 10_000)
        overdue = rng.randrange(0, outstanding + 1, 5_000)
        principal = outstanding + overdue
        emi = max(1, outstanding // rng.randint(20, 48))
        add_case(
            conn, case_id=case_id, borrower_id=f"B-{2001 + i}",
            display_name=f"{FIRST_NAMES[(i * 7) % 20]} {LAST_NAMES[(i * 3) % 20]}",
            persona=persona, principal_paise=principal,
            outstanding_paise=outstanding, overdue_paise=overdue,
            emi_paise=emi, missed_emis=missed, dpd=dpd,
            prior_partial_payments=rng.randint(0, 3),
        )
        add_evidence(conn, case_id, 1, "missed_emis", missed, "core_ledger", 1, at(9, 0))
        add_evidence(conn, case_id, 2, "dpd", dpd, "core_ledger", 1, at(9, 0))
        add_evidence(conn, case_id, 3, "outstanding_paise", outstanding, "core_ledger", 1, at(9, 0))
        add_consent(conn, case_id, "recovery_contact", "call", 1, at(9, 0), at(17, 0))


def seed(db_path: Path = DB_PATH) -> dict[str, int]:
    """Delete and recreate the DB, then insert all 79 cases. Returns counts."""
    db_path = Path(db_path)
    for suffix in ("", "-wal", "-shm"):
        candidate = Path(str(db_path) + suffix)
        if candidate.exists():
            candidate.unlink()

    init_db(db_path)
    conn = get_conn(db_path)
    try:
        with conn:
            seed_demo_cases(conn)
            seed_replay_cases(conn)
            seed_base_cases(conn)
        counts = {
            "cases": conn.execute("SELECT COUNT(*) FROM cases").fetchone()[0],
            "evidence": conn.execute("SELECT COUNT(*) FROM evidence_items").fetchone()[0],
            "consent": conn.execute("SELECT COUNT(*) FROM consent_ledger").fetchone()[0],
        }
    finally:
        conn.close()

    assert counts["cases"] == 79, counts
    assert counts["evidence"] >= 237, counts
    assert counts["consent"] >= 79, counts
    return counts


def warm_index() -> str:
    """Build the retrieval index once so the demo never downloads mid-run."""
    from app.ai.rag import RetrievalIndex

    index = RetrievalIndex()
    index.build()
    return index.mode


def main() -> int:
    counts = seed()
    print(f"seeded cases={counts['cases']} evidence={counts['evidence']} "
          f"consent={counts['consent']} -> {DB_PATH}")
    try:
        mode = warm_index()
    except Exception as exc:  # index warming is best-effort; startup rebuilds
        print(f"index warm-up skipped: {exc}")
    else:
        print(f"retrieval index warmed: mode={mode}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
