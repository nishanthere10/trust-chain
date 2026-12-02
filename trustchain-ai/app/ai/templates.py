"""Pre-approved message templates. They must never contain waiver language."""
from __future__ import annotations

TEMPLATES: dict[str, str] = {
    "outbound_call": (
        "Reminder: your loan account has overdue dues. "
        "Please contact our recovery helpline to discuss."
    ),
    "whatsapp_message": (
        "Your account has overdue dues. Kindly review and respond, "
        "or contact our helpline."
    ),
    "sms": "Overdue dues on your loan account. Contact our helpline to discuss.",
    "in_person_visit": (
        "Our representative will visit regarding your loan account. "
        "ID and notice will be shown."
    ),
    "demand_notice": (
        "A formal notice for overdue dues has been issued to your registered address."
    ),
    "human_review": (
        "Your case has been escalated to a human credit officer, "
        "who will contact you shortly."
    ),
    "no_action": "No further automated action on this account today.",
}
FALLBACK_ACTION = "human_review"


def template_for(action: str) -> str:
    return TEMPLATES.get(action, TEMPLATES[FALLBACK_ACTION])
