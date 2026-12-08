"""Load a case, its evidence and its consent ledger into typed structures.

Domain-generic via :class:`DomainConfig` (design.md §0, D9). No LLM, no I/O
beyond the three SQLite queries.
"""
from __future__ import annotations

import json
import sqlite3
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

IST = timezone(timedelta(hours=5, minutes=30))

# Trust tier vocabulary — schema.md §4.2.
TIER_OF_SOURCE: dict[str, int] = {
    "core_ledger": 1,
    "payment_gateway": 1,
    "policy_document": 1,
    "claims_system": 1,
    "settlement_feed": 2,
    "consent_ledger": 2,
    "agent_crm_note": 3,
    "claims_adjuster_note": 3,
    "borrower_chat": 4,
    "borrower_self_report": 4,
    "claimant_statement": 4,
}

LOAN_REQUIRED_FIELDS = (
    "missed_emis",
    "dpd",
    "outstanding_paise",
    "payment_status",
    "balance_paise",
    "after_hours_consent",
    "distress_note",
)

INSURANCE_REQUIRED_FIELDS = (
    "claim_amount_paise",
    "assessed_amount_paise",
    "claimed_amount_paise",
    "policy_status",
    "fraud_suspected",
)


@dataclass(frozen=True)
class DomainConfig:
    """Field and source mapping for one domain (design.md §0)."""

    name: str
    amount_field: str
    authority_field: str
    claim_field: str
    distress_flag_field: str
    mask_enabled: bool
    required_fields: tuple[str, ...]


DOMAINS: dict[str, DomainConfig] = {
    "loan_recovery": DomainConfig(
        name="loan_recovery",
        amount_field="outstanding_paise",
        authority_field="balance_paise",
        claim_field="payment_claim",
        distress_flag_field="distress_note",
        mask_enabled=True,
        required_fields=LOAN_REQUIRED_FIELDS,
    ),
    "insurance_claim": DomainConfig(
        name="insurance_claim",
        amount_field="claim_amount_paise",
        authority_field="claim_amount_paise",
        claim_field="claimed_amount_paise",
        distress_flag_field="fraud_suspected",
        mask_enabled=False,
        required_fields=INSURANCE_REQUIRED_FIELDS,
    ),
}


@dataclass(frozen=True)
class EvidenceItem:
    id: str
    field: str
    value: object
    source: str
    trust_tier: int
    ts: datetime
    is_verified: bool
    meta: dict


@dataclass(frozen=True)
class ConsentRecord:
    id: str
    purpose: str
    channel: str
    granted: bool
    granted_at: datetime | None
    expires_at: datetime | None
    created_at: datetime


@dataclass
class Case:
    id: str
    borrower_id: str
    display_name: str
    persona: str
    domain: str
    missed_emis: int
    dpd: int
    outstanding_paise: int
    prior_partial_payments: int
    dnd: bool
    grievance_status: str
    crm_status: str
    last_contact_at: datetime | None
    first_visit_notice_at: datetime | None


@dataclass
class EvidenceGraph:
    case: Case
    items: list[EvidenceItem]
    consent: list[ConsentRecord]
    config: DomainConfig
    context_time: datetime

    def by_field(self, field_name: str) -> list[EvidenceItem]:
        return [item for item in self.items if item.field == field_name]

    def has_tier1_token(self, token_field: str = "approved_waiver_token") -> bool:
        return any(
            item.field == token_field and item.trust_tier == 1 and item.value
            for item in self.items
        )

    def contact_events_last_7d(self, context_time: datetime | None = None) -> int:
        ctx = context_time or self.context_time
        window_start = ctx - timedelta(days=7)
        return sum(
            1
            for item in self.items
            if item.field == "contact_event" and window_start < item.ts <= ctx
        )

    def amount_paise(self) -> int:
        """Exposure used by the scorer, mapped per domain (design.md §0)."""
        if self.config.name == "loan_recovery":
            return self.case.outstanding_paise
        amounts = [item.value for item in self.by_field(self.config.amount_field)]
        numeric = [value for value in amounts if isinstance(value, int)]
        return max(numeric) if numeric else 0


def parse_ist(value: str) -> datetime:
    """Parse an ISO 8601 timestamp, require a tz offset, return IST.

    A naive datetime is rejected: mask and freshness comparisons are only safe
    when the caller states the timezone (api-design §1).
    """
    if not isinstance(value, str) or not value.strip():
        raise ValueError("context_time must be a non-empty ISO 8601 string")
    text = value.strip().replace("Z", "+00:00")
    try:
        parsed = datetime.fromisoformat(text)
    except ValueError as exc:
        raise ValueError(f"invalid ISO 8601 timestamp: {value!r}") from exc
    if parsed.tzinfo is None:
        raise ValueError("context_time must include a timezone offset")
    return parsed.astimezone(IST)


def _load_case(row: sqlite3.Row) -> Case:
    return Case(
        id=row["id"],
        borrower_id=row["borrower_id"],
        display_name=row["display_name"],
        persona=row["persona"],
        domain=row["domain"],
        missed_emis=row["missed_emis"],
        dpd=row["dpd"],
        outstanding_paise=row["outstanding_paise"],
        prior_partial_payments=row["prior_partial_payments"],
        dnd=bool(row["dnd"]),
        grievance_status=row["grievance_status"],
        crm_status=row["crm_status"],
        last_contact_at=parse_ist(row["last_contact_at"]) if row["last_contact_at"] else None,
        first_visit_notice_at=(
            parse_ist(row["first_visit_notice_at"]) if row["first_visit_notice_at"] else None
        ),
    )


def load_evidence_graph(
    case_id: str,
    conn: sqlite3.Connection,
    context_time: datetime,
) -> EvidenceGraph:
    """Load the case, evidence (ts ASC) and consent rows. Raises KeyError."""
    case_row = conn.execute("SELECT * FROM cases WHERE id = ?", (case_id,)).fetchone()
    if case_row is None:
        raise KeyError("CASE_NOT_FOUND")

    case = _load_case(case_row)
    config = DOMAINS.get(case.domain)
    if config is None:
        raise ValueError(f"unknown domain: {case.domain!r}")

    items: list[EvidenceItem] = []
    for row in conn.execute(
        "SELECT * FROM evidence_items WHERE case_id = ? ORDER BY ts ASC, id ASC",
        (case_id,),
    ):
        source = row["source"]
        tier = TIER_OF_SOURCE.get(source)
        if tier is None:
            raise ValueError(f"unknown evidence source: {source!r}")
        if int(row["trust_tier"]) != tier:
            raise ValueError(
                f"evidence {row['id']}: tier {row['trust_tier']} disagrees with "
                f"source {source!r} (expected {tier})"
            )
        items.append(
            EvidenceItem(
                id=row["id"],
                field=row["field"],
                value=json.loads(row["value_json"]),
                source=source,
                trust_tier=tier,
                ts=parse_ist(row["ts"]),
                is_verified=bool(row["is_verified"]),
                meta=json.loads(row["meta_json"] or "{}"),
            )
        )

    consent: list[ConsentRecord] = []
    for row in conn.execute(
        "SELECT * FROM consent_ledger WHERE case_id = ? ORDER BY created_at ASC, id ASC",
        (case_id,),
    ):
        consent.append(
            ConsentRecord(
                id=row["id"],
                purpose=row["purpose"],
                channel=row["channel"],
                granted=bool(row["granted"]),
                granted_at=parse_ist(row["granted_at"]) if row["granted_at"] else None,
                expires_at=parse_ist(row["expires_at"]) if row["expires_at"] else None,
                created_at=parse_ist(row["created_at"]),
            )
        )

    return EvidenceGraph(
        case=case,
        items=items,
        consent=consent,
        config=config,
        context_time=context_time,
    )


def active_consent(
    graph: EvidenceGraph,
    purpose: str,
    channel: str,
    context_time: datetime,
) -> bool:
    """True when the latest matching consent is granted and unexpired."""
    matches = [
        record
        for record in graph.consent
        if record.purpose == purpose
        and (channel == "any" or record.channel in (channel, "any"))
    ]
    if not matches:
        return False
    latest = max(matches, key=lambda record: record.granted_at or record.created_at)
    if not latest.granted:
        return False
    return latest.expires_at is None or latest.expires_at > context_time


_CONSENT_PURPOSES = frozenset(
    {"recovery_contact", "after_hours_contact", "visit", "waiver_offer", "data_processing"}
)
_GRANTED_VALUES = frozenset({"true", "1", "yes", "granted"})


def _obs_int(observations: list[dict[str, Any]], field_name: str, default: int = 0) -> int:
    for obs in reversed(observations):
        if obs.get("field") == field_name and obs.get("value") is not None:
            try:
                return max(0, int(obs["value"]))
            except (TypeError, ValueError):
                pass
    return default


def create_live_chat_case(
    conn: sqlite3.Connection,
    *,
    case_id: str,
    observations: list[dict[str, Any]],
    context_time: datetime,
    case_fields: dict[str, Any] | None = None,
    consent_records: list[dict[str, Any]] | None = None,
) -> Case:
    """Persist a live chat (or inline) case and ONLY explicitly observed evidence.

    Never backfills missing numeric/status fields into ``evidence_items`` so
    ``calculate_confidence`` reports absent fields honestly.
    """
    from app.db import begin_immediate

    now_iso = context_time.astimezone(IST).isoformat(timespec="seconds")
    cf = dict(case_fields or {})

    dnd_obs = next((o for o in reversed(observations) if o.get("field") == "dnd"), None)
    dnd_val = bool(cf.get("dnd", False))
    if dnd_obs is not None:
        raw = dnd_obs.get("value")
        dnd_val = bool(raw) and str(raw).strip().lower() not in ("false", "0", "no")

    grievance_val = str(cf.get("grievance_status") or "none")
    gr_obs = next((o for o in reversed(observations) if o.get("field") == "grievance_status"), None)
    if gr_obs is not None and str(gr_obs.get("value", "")).strip().lower() == "active":
        grievance_val = "active"

    visit_obs = next(
        (o for o in reversed(observations) if o.get("field") == "visit_notice_24h"), None
    )
    visit_notice = cf.get("first_visit_notice_at")
    if isinstance(visit_notice, str) and visit_notice.strip():
        visit_notice = parse_ist(visit_notice).isoformat(timespec="seconds")
    elif visit_obs is not None and (
        visit_obs.get("value") is True
        or str(visit_obs.get("value", "")).strip().lower() in _GRANTED_VALUES
    ):
        visit_notice = (context_time - timedelta(hours=36)).astimezone(IST).isoformat(
            timespec="seconds"
        )
    else:
        visit_notice = None

    last_contact = cf.get("last_contact_at")
    last_contact_iso = (
        parse_ist(last_contact).isoformat(timespec="seconds")
        if isinstance(last_contact, str) and last_contact.strip()
        else None
    )

    ev_rows = []
    consent_rows = []
    for idx, obs in enumerate(observations, start=1):
        field_name = str(obs["field"])
        source = str(obs.get("source") or "borrower_chat").strip()
        tier_raw = obs.get("trust_tier", obs.get("trustTier"))
        tier = int(tier_raw) if tier_raw is not None else TIER_OF_SOURCE.get(source, 3)
        ts_raw = obs.get("ts")
        ts = parse_ist(ts_raw) if isinstance(ts_raw, str) and ts_raw.strip() else context_time
        ts_iso = ts.astimezone(IST).isoformat(timespec="seconds")
        is_verified = int(bool(obs.get("is_verified", tier <= 2)))
        meta = dict(obs.get("meta") or {})
        ev_rows.append(
            (
                f"EV-{case_id}-{idx:02d}",
                case_id,
                field_name,
                json.dumps(obs.get("value")),
                source,
                tier,
                ts_iso,
                now_iso,
                is_verified,
                json.dumps(meta),
            )
        )
        if consent_records is None and field_name in _CONSENT_PURPOSES:
            val = obs.get("value")
            granted = int(
                val is True or str(val).strip().lower() in _GRANTED_VALUES
            )
            channel = str(meta.get("channel") or "any")
            expires_iso = (
                (ts + timedelta(days=30)).astimezone(IST).isoformat(timespec="seconds")
                if granted
                else None
            )
            consent_rows.append(
                (
                    f"CON-{case_id}-{len(consent_rows) + 1:02d}",
                    case_id,
                    field_name,
                    channel,
                    granted,
                    ts_iso if granted else None,
                    expires_iso,
                    f"Observed via {source}",
                    now_iso,
                )
            )

    for item in consent_records or []:
        consent_rows.append(
            (
                f"CON-{case_id}-{len(consent_rows) + 1:02d}",
                case_id,
                item["purpose"],
                item["channel"],
                int(item["granted"]),
                parse_ist(item["granted_at"]).isoformat(timespec="seconds")
                if item.get("granted_at")
                else None,
                parse_ist(item["expires_at"]).isoformat(timespec="seconds")
                if item.get("expires_at")
                else None,
                item.get("notes"),
                now_iso,
            )
        )

    begin_immediate(conn)
    try:
        conn.execute(
            """
            INSERT INTO cases
               (id, borrower_id, display_name, persona, domain, loan_type,
                principal_paise, outstanding_paise, overdue_paise, emi_paise,
                missed_emis, dpd, prior_partial_payments, dnd, grievance_status,
                crm_status, last_contact_at, first_visit_notice_at, data_label,
                created_at, meta_json)
            VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
            ON CONFLICT(id) DO UPDATE SET
                borrower_id = excluded.borrower_id,
                display_name = excluded.display_name,
                persona = excluded.persona,
                domain = excluded.domain,
                loan_type = excluded.loan_type,
                principal_paise = excluded.principal_paise,
                outstanding_paise = excluded.outstanding_paise,
                overdue_paise = excluded.overdue_paise,
                emi_paise = excluded.emi_paise,
                missed_emis = excluded.missed_emis,
                dpd = excluded.dpd,
                prior_partial_payments = excluded.prior_partial_payments,
                dnd = excluded.dnd,
                grievance_status = excluded.grievance_status,
                crm_status = excluded.crm_status,
                last_contact_at = excluded.last_contact_at,
                first_visit_notice_at = excluded.first_visit_notice_at
            """,
            (
                case_id,
                str(cf.get("borrower_id") or "LIVE-SESSION"),
                str(cf.get("display_name") or "Live Chatbot Session"),
                str(cf.get("persona") or "live_chat"),
                str(cf.get("domain") or "loan_recovery"),
                cf.get("loan_type", "personal_loan"),
                int(cf["principal_paise"])
                if "principal_paise" in cf
                else _obs_int(observations, "principal_paise"),
                int(cf["outstanding_paise"])
                if "outstanding_paise" in cf
                else _obs_int(observations, "outstanding_paise"),
                int(cf["overdue_paise"])
                if "overdue_paise" in cf
                else _obs_int(observations, "overdue_paise"),
                int(cf["emi_paise"])
                if "emi_paise" in cf
                else _obs_int(observations, "emi_paise"),
                int(cf["missed_emis"])
                if "missed_emis" in cf
                else _obs_int(observations, "missed_emis"),
                int(cf["dpd"]) if "dpd" in cf else _obs_int(observations, "dpd"),
                int(cf["prior_partial_payments"])
                if "prior_partial_payments" in cf
                else _obs_int(observations, "prior_partial_payments"),
                int(dnd_val),
                grievance_val,
                str(cf.get("crm_status") or "ACTIVE_FOLLOWUP"),
                last_contact_iso,
                visit_notice,
                "SYNTHETIC",
                now_iso,
                json.dumps({"source": str(cf.get("source") or "live_chat")}),
            ),
        )
        conn.execute("DELETE FROM consent_ledger WHERE case_id = ?", (case_id,))
        conn.execute("DELETE FROM evidence_items WHERE case_id = ?", (case_id,))
        if ev_rows:
            conn.executemany(
                """
                INSERT INTO evidence_items
                   (id, case_id, field, value_json, source, trust_tier, ts, ingested_at, is_verified, meta_json)
                VALUES (?,?,?,?,?,?,?,?,?,?)
                """,
                ev_rows,
            )
        if consent_rows:
            conn.executemany(
                """
                INSERT INTO consent_ledger
                   (id, case_id, purpose, channel, granted, granted_at, expires_at, notes, created_at)
                VALUES (?,?,?,?,?,?,?,?,?)
                """,
                consent_rows,
            )
        conn.commit()
    except Exception:
        conn.rollback()
        raise

    return load_evidence_graph(case_id, conn, context_time).case
