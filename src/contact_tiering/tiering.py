"""The tier decision for one contact: E first, then D, then A, B or C for what is left.

* **E** - ``do_not_contact`` is set, or the automatic gate gave one of its five reasons (never
  for a contact already suggested to the client).
* **D** - no sendable email, unless the stored address already sits on the current company's
  domain (reachable now). In onboarding the email waterfall applies D after this step instead;
  see :mod:`contact_tiering.tier_d`.
* **C** - not an ideal-client (ICP) fit: a connector.
* **B** - an ICP fit with no client evidence (a prospect), or a past client silent for more
  than 183 days.
* **A** - an ICP fit with client evidence, spoken to within the last 183 days.
"""

from __future__ import annotations

from datetime import date
from typing import Optional, Tuple

from .evidence import email_on_current_company, has_client_evidence, moved_company
from .models import SENDABLE_STATUSES, Contact
from .tier_e import AUTO_REASONS

E_LABELS = {
    "client_dnc": "the client said do not contact (bad contact report or digest button)",
    "wrong_linkedin": "wrong LinkedIn match flagged, no replacement found",
    "current-coworker": "works at the client's own company",
    "cold_outreach": "cold outreach: one-sided, never a real conversation",
    "newsletter": "newsletter or mass mailing only",
    "competitor": "competitor: sells what the client sells",
    "vendor": "vendor: a supplier the client pays",
}

# Production value: a client is active only if spoken to within six months. The same window
# decides when a dormant contact becomes eligible for reactivation.
CLIENT_ACTIVE_DAYS = 183


def days_silent(contact: Contact, today: date) -> Optional[int]:
    """Days since the last interaction, or None when there never was one."""
    if contact.last_interaction is None:
        return None
    return (today - contact.last_interaction).days


def is_sendable(status: str) -> bool:
    """True for 'verified' and 'verified (manual)'."""
    return (status or "").strip().lower() in SENDABLE_STATUSES


def assign_tier(contact: Contact, today: date, *, apply_unreachable_d: bool = True,
                stay_tier_a: bool = False) -> Tuple[str, str]:
    """Return ``(tier, reason)``. Pure: reads the contact, changes nothing.

    ``apply_unreachable_d`` is turned off only when tiering runs before the email waterfall
    (onboarding), because no contact has an email status yet and every one would land in D.
    """
    if contact.do_not_contact:
        return "E", E_LABELS.get(contact.dnc_reason, "do not contact, set by the operator")
    if contact.dnc_reason in AUTO_REASONS and contact.last_suggested is None:
        return "E", E_LABELS[contact.dnc_reason]

    if apply_unreachable_d and not is_sendable(contact.email_status):
        if not email_on_current_company(contact):
            return "D", f"no sendable email (status '{contact.email_status or 'none'}')"

    if not contact.icp:
        return "C", f"connector, not an ideal-client fit: {contact.icp_reason or 'no match'}"
    if not has_client_evidence(contact):
        if moved_company(contact):
            return "B", "prospect: evidence was earned at a company they left"
        return "B", "prospect: ideal-client fit, no client evidence yet"
    if stay_tier_a:
        return "A", "client evidence; this client keeps past clients in Tier A"
    days = days_silent(contact, today)
    if days is None:
        return "A", "ideal-client fit with client evidence (no interaction date to age it)"
    if days > CLIENT_ACTIVE_DAYS:
        return "B", f"past client: silent {days} days (more than {CLIENT_ACTIVE_DAYS})"
    return "A", f"active client: client evidence, last spoke {days} days ago"


def apply_operator_lock(contact: Contact, tier: str, reason: str) -> Tuple[str, str]:
    """Honour a relationship type the operator pinned, except where facts outrank it.

    E and D always win (they are states, not opinions). A pinned 'client' is broken when the
    person moved to a company with no client evidence: the pin described the old employer.
    """
    lock = contact.relationship_lock
    if lock not in ("client", "prospect", "connector") or tier in ("D", "E"):
        return tier, reason
    if lock == "client" and moved_company(contact) and not has_client_evidence(contact):
        return tier, f"pinned 'client' overridden: moved company with no evidence ({reason})"
    locked = {"client": "A", "prospect": "B", "connector": "C"}[lock]
    return locked, f"operator pinned relationship type '{lock}'"
