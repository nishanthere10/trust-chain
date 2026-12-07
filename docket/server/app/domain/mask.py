"""Policy mask: the deterministic compliance gate (design.md §1, D2).

Rules run in order; the first hit decides ``final_action`` but every triggered
rule id is collected so the audit record shows all applicable obligations.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timedelta

from app.domain.evidence import IST, Case, EvidenceGraph, active_consent

RULE_CONTACT_HOURS = "RBI/2026-27/223:454Y(4)"
RULE_DND = "INTERNAL/CONTACT_PREFERENCE_DND"
RULE_WEEKLY_CAP = "INTERNAL/WEEKLY_CONTACT_CAP"
RULE_VISIT_NOTICE = "RBI/2026-27/223:454L"
RULE_GRIEVANCE = "INTERNAL/ACTIVE_GRIEVANCE_FREEZE"

CHANNEL_OF_ACTION: dict[str, str] = {
    "outbound_call": "call",
    "whatsapp_message": "whatsapp",
    "sms": "sms",
    "email": "email",
    "in_person_visit": "visit",
}
CONTACT_ACTIONS = {"call", "whatsapp", "sms", "visit"}


@dataclass
class MaskResult:
    blocked: bool
    final_action: str
    scheduled_for: str | None
    rule_ids: list[str] = field(default_factory=list)


def _next_day_nine(context_time: datetime) -> str:
    next_day = (context_time + timedelta(days=1)).date()
    return datetime(
        next_day.year, next_day.month, next_day.day, 9, 0, tzinfo=IST
    ).isoformat(timespec="seconds")


def apply_mask(
    case: Case,
    proposed_action: str,
    context_time: datetime,
    graph: EvidenceGraph,
) -> MaskResult:
    """Apply the five ordered mask rules. Insurance is a no-op (D9)."""
    if not graph.config.mask_enabled:
        return MaskResult(blocked=False, final_action=proposed_action, scheduled_for=None)

    channel = CHANNEL_OF_ACTION.get(proposed_action)
    hour = context_time.hour

    triggered: list[str] = []
    blocked = False
    final_action = proposed_action
    scheduled_for: str | None = None

    def hit(rule_id: str, action: str, scheduled: str | None) -> None:
        nonlocal blocked, final_action, scheduled_for
        triggered.append(rule_id)
        if not blocked:
            blocked = True
            final_action = action
            scheduled_for = scheduled

    # 1. Contact hours 08:00–19:00 IST, unless after-hours consent is active.
    if (
        channel in CONTACT_ACTIONS
        and (hour < 8 or hour >= 19)
        and not active_consent(graph, "after_hours_contact", channel, context_time)
    ):
        hit(RULE_CONTACT_HOURS, "whatsapp_message", _next_day_nine(context_time))

    # 2. DND, unless recovery-contact consent is active.
    if case.dnd and not active_consent(
        graph, "recovery_contact", channel or "any", context_time
    ):
        hit(RULE_DND, "no_action", None)

    # 3. Weekly contact cap.
    if graph.contact_events_last_7d(context_time) >= 3:
        hit(RULE_WEEKLY_CAP, "no_action", None)

    # 4. In-person visit needs a full day of notice.
    if proposed_action == "in_person_visit":
        notice = case.first_visit_notice_at
        if notice is None or context_time - notice < timedelta(hours=24):
            scheduled = (
                (notice + timedelta(hours=24)).isoformat(timespec="seconds")
                if notice is not None
                else None
            )
            hit(RULE_VISIT_NOTICE, "whatsapp_message", scheduled)

    # 5. Active grievance freezes outreach.
    if case.grievance_status == "active":
        hit(RULE_GRIEVANCE, "no_action", None)

    return MaskResult(
        blocked=blocked,
        final_action=final_action,
        scheduled_for=scheduled_for,
        rule_ids=triggered,
    )
