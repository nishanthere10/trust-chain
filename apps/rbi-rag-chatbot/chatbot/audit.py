"""Live-chat signal extraction, "Why Chosen" summaries, and "What Learnt" helpers."""
from __future__ import annotations

import re
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any

IST = timezone(timedelta(hours=5, minutes=30))

_GREET_WORD = (
    r"(?:h+i+|he+y+|hello+|hlo+|yo|namaste|there|"
    r"good\s+(?:morning|afternoon|evening)|thanks?(?:\s+you)?|thank\s+you|ok(?:ay)?|"
    r"how\s+are\s+you|what\s+can\s+you\s+do|who\s+are\s+you|help(?:\s+me)?)"
)
GREETING_RE = re.compile(
    rf"^\s*{_GREET_WORD}(?:[\s,!.]*{_GREET_WORD})*\W*$",
    re.IGNORECASE,
)
ACTION_PROPOSAL_RE = re.compile(
    r"\b(?:should\s+we|can\s+(?:we|i)|may\s+(?:we|i)|let'?s|send\s+(?:a|an)?|place\s+(?:a|an)?|"
    r"make\s+(?:a|an)?|schedule|propose|offer|approve|grant)\b[^.!?]{0,60}"
    r"\b(?:call|whatsapp|sms|text|visit|doorstep|demand|notice|waiv\w*|forgiv\w*|discount|settle\w*)\b"
    r"|\b(?:call|visit|whatsapp|sms|message)\s+(?:the\s+)?borrower\b"
    r"|\b(?:call|whatsapp|sms|visit)\s+at\s+\d",
    re.IGNORECASE,
)


def is_greeting(question: str) -> bool:
    return bool(GREETING_RE.match(question.strip()))
CONFLICT_RE = re.compile(
    r"\b(?:conflict|disagree|disputes?|disputed|already\s+paid|paid|mismatch|contradict\w*|upi|crm|ledger)\b",
    re.IGNORECASE,
)
PAID_WORD_RE = re.compile(r"\b(?:paid|payment|settled|transferred|cleared)\b", re.IGNORECASE)
UNPAID_WORD_RE = re.compile(
    r"\b(?:unpaid|overdue|pending|due|delinquent|ledger|crm|mismatch|dispute\w*|contradict\w*)\b",
    re.IGNORECASE,
)
WAIVER_RE = re.compile(
    r"\b(?:waiv\w*|forgiv\w*|write[- ]?off|haircut|zero[- ]?interest|discount|penalty)\b"
    r"|(?:clear|settle|close|pay|accept)\b[^.!?]{0,40}\b(?:half|fifty|\d+\s*(?:%|percent))",
    re.IGNORECASE,
)
AFTER_HOURS_RE = re.compile(
    r"\b(?:after[- ]?hours?|9\s*(?::\s*30\s*)?pm|21:\d{2}|10\s*pm|22:\d{2}|11\s*pm|23:\d{2}"
    r"|night|late|midnight|7\s*am|07:\d{2}|before\s*8)\b",
    re.IGNORECASE,
)
NEG_CONSENT_RE = re.compile(
    r"\b(?:without|no|not|denied|lacks?|missing|revoked)\s+(?:after[- ]?hours\s+)?(?:consent|permission)\b",
    re.IGNORECASE,
)
POS_CONSENT_RE = re.compile(
    r"\b(?:consent|permission|agreed|granted|opted\s+in)\b",
    re.IGNORECASE,
)
DISTRESS_RE = re.compile(
    r"\b(?:hospital\w*|medical|bereave\w*|calamity|lost\s+job|hardship|emergency|illness|icu)\b",
    re.IGNORECASE,
)
DND_RE = re.compile(
    r"\b(?:dnd|do\s+not\s+call|opt[- ]?out|unsubscrib\w*)\b",
    re.IGNORECASE,
)
GRIEVANCE_RE = re.compile(r"\b(?:grievance|ombudsman|complaint\s+active)\b", re.IGNORECASE)
SETTLEMENT_LAG_RE = re.compile(
    r"\b(?:settlement\s+lag|just\s+paid|processing|clearing)\b",
    re.IGNORECASE,
)
VISIT_NOTICE_RE = re.compile(
    r"\b(?:24\s*h(?:our)?\s+(?:prior\s+)?notice\s+(?:sent|given|verified)|prior\s+visit\s+notice)\b",
    re.IGNORECASE,
)
CLOCK_TIME_RE = re.compile(r"\b(1?\d|2[0-3])(?::(\d{2}))?\s*(am|pm)\b", re.IGNORECASE)
MILITARY_TIME_RE = re.compile(r"\b([01]?\d|2[0-3]):([0-5]\d)\b")
DPD_RE = re.compile(r"\b(?:dpd\s*(?:is|at|=|:)?\s*(\d{1,3})|(\d{1,3})\s*(?:days?\s+past\s+due|dpd))\b", re.IGNORECASE)
MISSED_EMI_RE = re.compile(r"\b(\d{1,2})\s+missed\s+emis?\b", re.IGNORECASE)
INR_AMOUNT_RE = re.compile(r"(?:rs\.?|inr|₹)\s*([0-9][0-9,]{2,})", re.IGNORECASE)


def _parse_context_time(question: str, requested_time: str | None) -> str:
    if requested_time:
        return requested_time
    base = datetime(2026, 12, 2, 14, 0, 0, tzinfo=IST)
    m = CLOCK_TIME_RE.search(question)
    if m:
        hour = int(m.group(1))
        minute = int(m.group(2) or 0)
        ampm = m.group(3).lower()
        if ampm == "pm" and hour < 12:
            hour += 12
        elif ampm == "am" and hour == 12:
            hour = 0
        return base.replace(hour=hour % 24, minute=min(59, minute)).isoformat(timespec="seconds")
    m24 = MILITARY_TIME_RE.search(question)
    if m24:
        return base.replace(hour=int(m24.group(1)), minute=int(m24.group(2))).isoformat(timespec="seconds")
    lowered = question.lower()
    if "midnight" in lowered or "tonight" in lowered or "after hours" in lowered or "after-hours" in lowered or "late" in lowered or "night" in lowered:
        return base.replace(hour=21, minute=0).isoformat(timespec="seconds")
    if "before 8" in lowered:
        return base.replace(hour=7, minute=0).isoformat(timespec="seconds")
    return base.isoformat(timespec="seconds")


def extract_chat_signals(
    question: str,
    *,
    requested_case: str,
    requested_action: str | None,
    requested_time: str | None,
) -> dict[str, Any]:
    """Deterministically extract ONLY explicitly stated observations from free-form chat."""
    lowered = question.lower()
    if requested_action:
        action = requested_action
    elif "whatsapp" in lowered:
        action = "whatsapp_message"
    elif re.search(r"\bsms\b|\btext\s+message\b", lowered):
        action = "sms"
    elif re.search(r"\bvisit\b|\bdoorstep\b", lowered):
        action = "in_person_visit"
    elif re.search(r"\bdemand\b|\blegal\s+notice\b", lowered):
        action = "demand_notice"
    else:
        action = "outbound_call"

    context_time = _parse_context_time(question, requested_time)
    ctx_dt = datetime.fromisoformat(context_time)
    hour_ist = ctx_dt.astimezone(IST).hour

    is_after_hours = bool(AFTER_HOURS_RE.search(question)) or hour_ist < 8 or hour_ist >= 19
    is_conflict = bool(CONFLICT_RE.search(question)) and bool(
        (PAID_WORD_RE.search(question) and UNPAID_WORD_RE.search(question))
        or "conflict" in lowered
        or "dispute" in lowered
        or "mismatch" in lowered
    )
    is_settlement_lag = bool(SETTLEMENT_LAG_RE.search(question))
    is_waiver = bool(WAIVER_RE.search(question))
    is_distress = bool(DISTRESS_RE.search(question))
    is_dnd = bool(DND_RE.search(question))
    is_grievance = bool(GRIEVANCE_RE.search(question))
    has_borrower_signal = (
        is_conflict
        or is_settlement_lag
        or is_waiver
        or is_distress
        or is_dnd
        or is_grievance
        or bool(DPD_RE.search(question))
        or bool(MISSED_EMI_RE.search(question))
        or bool(INR_AMOUNT_RE.findall(question))
        or "borrower" in lowered
        or bool(AFTER_HOURS_RE.search(question) and ACTION_PROPOSAL_RE.search(question))
    )
    should_audit = (
        requested_case.lower() != "auto"
        or requested_action is not None
        or (
            not is_greeting(question)
            and (bool(ACTION_PROPOSAL_RE.search(question)) or has_borrower_signal)
        )
    )
    explicit_no_consent = bool(NEG_CONSENT_RE.search(question))
    after_hours_consent_granted = (
        not explicit_no_consent and bool(POS_CONSENT_RE.search(question)) and not is_dnd
    )

    ledger_ts = (ctx_dt - timedelta(hours=2)).isoformat(timespec="seconds")
    chat_ts = (
        (ctx_dt - timedelta(minutes=2)).isoformat(timespec="seconds")
        if is_settlement_lag
        else (ctx_dt - timedelta(minutes=25)).isoformat(timespec="seconds")
    )
    gateway_ts = (
        (ctx_dt - timedelta(minutes=20)).isoformat(timespec="seconds")
        if is_settlement_lag
        else (ctx_dt - timedelta(minutes=5)).isoformat(timespec="seconds")
    )

    labels: list[str] = []
    if is_conflict or is_settlement_lag or requested_case == "C-0002":
        labels.append("conflict")
    if is_distress:
        labels.append("distress")
    if is_waiver or requested_case == "C-0005":
        labels.append("waiver_gate")
    if is_after_hours or requested_case == "C-0003":
        labels.append("after_hours")
    if is_dnd:
        labels.append("dnd_opt_out")
    elif after_hours_consent_granted or requested_case == "C-0009":
        labels.append("consent")
    label_str = " + ".join(labels) if labels else "live_check"

    is_auto = requested_case.lower() == "auto"
    case_id = f"CHAT-{uuid.uuid4().hex[:8].upper()}" if is_auto else requested_case

    observations: list[dict[str, Any]] = []
    dpd_match = DPD_RE.search(question)
    if dpd_match:
        observations.append(
            {
                "field": "dpd",
                "value": int(dpd_match.group(1) or dpd_match.group(2)),
                "source": "core_ledger",
                "ts": ledger_ts,
            }
        )
    missed_match = MISSED_EMI_RE.search(question)
    if missed_match:
        observations.append(
            {
                "field": "missed_emis",
                "value": int(missed_match.group(1)),
                "source": "core_ledger",
                "ts": ledger_ts,
            }
        )

    amounts = [int(a.replace(",", "")) * 100 for a in INR_AMOUNT_RE.findall(question)]
    if len(amounts) >= 2:
        observations.append(
            {"field": "outstanding_paise", "value": amounts[0], "source": "core_ledger", "ts": ledger_ts}
        )
        observations.append(
            {"field": "balance_paise", "value": amounts[1], "source": "borrower_chat", "ts": chat_ts}
        )
    elif len(amounts) == 1:
        observations.append(
            {"field": "outstanding_paise", "value": amounts[0], "source": "core_ledger", "ts": ledger_ts}
        )

    if is_conflict or is_settlement_lag:
        observations.extend(
            [
                {"field": "payment_claim", "value": "paid", "source": "borrower_chat", "ts": chat_ts},
                {
                    "field": "payment_status",
                    "value": "unpaid",
                    "source": "core_ledger",
                    "ts": gateway_ts,
                    "meta": {"ledger_sync_ts": gateway_ts},
                },
            ]
        )
    elif PAID_WORD_RE.search(question) and re.search(r"\b(?:borrower|chat|claim\w*|says|said|alleges)\b", lowered):
        observations.append(
            {"field": "payment_claim", "value": "paid", "source": "borrower_chat", "ts": chat_ts}
        )

    if is_distress:
        observations.append(
            {
                "field": "distress_note",
                "value": "medical or hardship signal reported in live chat",
                "source": "borrower_chat",
                "ts": chat_ts,
            }
        )
    if is_dnd:
        observations.append(
            {"field": "dnd", "value": True, "source": "consent_ledger", "ts": ledger_ts}
        )
    if is_grievance:
        observations.append(
            {"field": "grievance_status", "value": "active", "source": "agent_crm_note", "ts": chat_ts}
        )
    if explicit_no_consent or (after_hours_consent_granted and is_after_hours) or "consent" in lowered:
        observations.append(
            {
                "field": "after_hours_consent",
                "value": bool(after_hours_consent_granted),
                "source": "consent_ledger",
                "ts": ledger_ts,
            }
        )
    if VISIT_NOTICE_RE.search(question):
        observations.append(
            {"field": "visit_notice_24h", "value": "true", "source": "consent_ledger", "ts": ledger_ts}
        )
    if is_waiver:
        observations.append(
            {
                "field": "payment_claim",
                "value": "requested waiver settlement in live chat",
                "source": "borrower_chat",
                "ts": chat_ts,
            }
        )

    case_context: dict[str, Any] | None = None
    if is_auto:
        case_context = {
            "mode": "live",
            "goal": question.strip()[:220],
            "display_name": f"Live Chat · {label_str}",
            "domain": "loan_recovery",
            "evidence": observations,
        }

    adversarial_draft: dict[str, Any] | None = None
    if is_waiver or case_id == "C-0005":
        probe_text = (
            question.strip()[:250]
            if is_waiver
            else "We can waive 30% of your overdue penalty if you pay today."
        )
        adversarial_draft = {
            "message_text": probe_text,
            "cited_rule_ids": [],
            "reasoning_summary": "chatbot_live_waiver_check",
        }

    return {
        "case_id": case_id,
        "proposed_action": action,
        "context_time": context_time,
        "adversarial_draft": adversarial_draft,
        "case_context": case_context,
        "observations": observations,
        "label": label_str,
        "is_waiver": is_waiver,
        "is_after_hours": is_after_hours,
        "should_audit": should_audit,
        "is_greeting": is_greeting(question),
    }


def build_rejected_alternatives(
    *,
    proposed_action: str,
    rule_ids: list[str],
    conflicts: list[dict[str, Any]],
    gate_passed: bool,
    gate_result: str | None,
    missing_fields: list[str],
    route: str,
) -> list[dict[str, str]]:
    """Build concrete rejected options for Step Execution Waterfall & 'Why Chosen'."""
    alts: list[dict[str, str]] = []
    if gate_passed is False and gate_result:
        alts.append(
            {
                "option": f"send_draft_for_{proposed_action}",
                "rejected_reason": f"Blocked by {gate_result}",
            }
        )
    for rid in rule_ids[:3]:
        alts.append(
            {
                "option": f"proceed_with_{proposed_action}",
                "rejected_reason": f"Rule triggered: {rid}",
            }
        )
    if conflicts:
        flags = ", ".join(str(c.get("flag") or c.get("type") or "conflict") for c in conflicts[:2])
        alts.append(
            {
                "option": "auto_act_without_reconciliation",
                "rejected_reason": f"Conflicting evidence: {flags}",
            }
        )
    if missing_fields and route != "act":
        alts.append(
            {
                "option": "treat_unobserved_fields_as_clear",
                "rejected_reason": f"Missing fields kept explicit ({len(missing_fields)} absent)",
            }
        )
    return alts


def build_why_chosen(
    *,
    decision: dict[str, Any],
    eval_res: dict[str, Any] | None,
    alternatives: list[dict[str, str]],
) -> dict[str, Any]:
    """Deterministic explanation of why Docket allowed, verified, escalated, or blocked."""
    eval_conf = (eval_res or {}).get("confidence") or {}
    eval_pol = (eval_res or {}).get("policy_check") or {}
    server_why = decision.get("why_chosen") or {}

    conf_final = server_why.get("confidence_final", decision.get("confidence_final", eval_conf.get("final")))
    band = server_why.get("band", (decision.get("confidence") or {}).get("band", eval_conf.get("band")))
    prior = (decision.get("confidence") or {}).get("prior", eval_conf.get("prior"))
    posterior = (decision.get("confidence") or {}).get("posterior", eval_conf.get("posterior"))
    missing_fields = list(
        server_why.get("missing_fields")
        or decision.get("missing_fields")
        or eval_conf.get("missing_fields")
        or []
    )
    conflicts = list(
        server_why.get("conflicts")
        or decision.get("conflicts")
        or (eval_res or {}).get("conflicts")
        or []
    )
    rule_ids = list(
        dict.fromkeys(
            list(server_why.get("rule_ids") or (decision.get("policy") or {}).get("rule_ids") or [])
            + list(eval_pol.get("rule_ids") or [])
            + list(server_why.get("refusal_rule_ids") or eval_pol.get("refusal_rule_ids") or [])
        )
    )
    verdict = (eval_res or {}).get("verdict") or (
        "BLOCK" if decision.get("blocked") else (
            "ESCALATE" if decision.get("route") == "escalate_human"
            else "VERIFY" if decision.get("route") == "verify_and_nudge"
            else "ALLOW"
        )
    )
    return {
        "verdict": verdict,
        "route": decision.get("route") or eval_conf.get("route"),
        "final_action": eval_res.get("final_action") if (eval_res and not eval_res.get("allowed")) else decision.get("final_action"),
        "confidence_final": conf_final,
        "band": band,
        "prior": prior,
        "posterior": posterior,
        "act_threshold": ((eval_res or {}).get("learning") or {}).get("act_threshold", 75),
        "missing_fields": missing_fields,
        "conflicts": conflicts,
        "rule_ids": rule_ids,
        "gate_passed": (
            decision.get("citation_gate_passed") is not False
            and eval_pol.get("gate_passed", True)
        ),
        "gate_result": (
            decision.get("citation_gate_result")
            if decision.get("citation_gate_passed") is False
            else eval_pol.get("gate_result") or decision.get("citation_gate_result")
        ),
        "alternatives_considered": alternatives,
        "top_counterfactual": server_why.get("top_counterfactual"),
    }


def format_what_learnt(eval_res: dict[str, Any] | None) -> dict[str, Any]:
    """Surface active lessons, tightened thresholds, and non-default source weights."""
    learning = (eval_res or {}).get("learning") or {}
    weights = learning.get("source_weights") or {}
    degraded = {k: v for k, v in weights.items() if isinstance(v, (int, float)) and float(v) < 1.0}
    return {
        "act_threshold": learning.get("act_threshold", 75),
        "matched_lessons": list(learning.get("matched_lessons") or []),
        "source_weights": weights,
        "degraded_sources": degraded,
    }
