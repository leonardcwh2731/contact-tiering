"""Tier D: people we cannot reach today.

The email waterfall (see the sibling repo ``email-enrichment-waterfall``) owns this decision
because it is the step that knows whether a deliverable address exists. Three routes lead to D:

1. **Nothing deliverable found.** Every provider missed and the stored address is not on the
   person's current company domain, or BounceBan says the stored one bounces.
2. **A former employer's address.** The stored address belongs to a company the person left and
   no current one was found. No "keep the stored address" rescue applies.
3. **A bounced send.** The client emailed the contact and it bounced.

Whatever A, B or C tier the contact would have had is saved in ``intended_tier`` (never
overwritten), so a separate recover step can put them back once an address is found. Tier E
always wins: a do-not-contact person is never moved to D.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

from .evidence import domain_of
from .models import NOT_FOUND, REACHABLE_TIERS, VERIFIED, VERIFIED_MANUAL, Contact
from .ports import Deliverability


@dataclass
class WaterfallOutcome:
    """What the email waterfall reported for one contact."""

    status: str  # verified | not_found | outage
    email: str = ""
    stale_address: bool = False  # the stored address belongs to a former employer


def is_tier_e(contact: Contact) -> bool:
    """E wins over D: any do-not-contact flag or reason keeps the contact out of D."""
    return contact.tier == "E" or contact.do_not_contact or bool(contact.dnc_reason)


def stored_address_plausible(contact: Contact) -> bool:
    """True when the stored address sits on the person's current company domain."""
    dom = domain_of(contact.work_email)
    if not dom:
        return False
    if contact.company_domain and dom == contact.company_domain.lower():
        return True
    label = dom.split(".")[0]
    words = [w for w in contact.company_name.lower().replace("&", " ").split() if len(w) >= 4]
    return any(w in label for w in words)


def demote_to_d(contact: Contact, reason: str) -> None:
    """Move a contact to D, saving the reachable tier it would have had."""
    if contact.tier in REACHABLE_TIERS and not contact.intended_tier:
        contact.intended_tier = contact.tier
    contact.tier = "D"
    contact.rank = None
    contact.tier_reason = reason


def apply_waterfall(contact: Contact, outcome: WaterfallOutcome,
                    verifier: Deliverability) -> str:
    """Apply one waterfall result. Returns a short label of what happened.

    An outage is never a miss: nothing is written. A found address never restores a saved tier
    by itself; that is the recover step's job.
    """
    if outcome.status == "outage":
        return "outage: nothing changed"
    if outcome.status == "verified":
        contact.email_status = VERIFIED
        if outcome.email:
            contact.work_email = outcome.email
        return "verified address found"

    contact.email_status = NOT_FOUND
    if is_tier_e(contact):
        contact.rank = None
        return "not found, stays E (do-not-contact wins over D)"
    if outcome.stale_address:
        demote_to_d(contact, "address belongs to a former employer and no current one was found")
        return "former employer address: D"
    if contact.tier in REACHABLE_TIERS and stored_address_plausible(contact):
        verdict = verifier.verify(contact.work_email)
        if verdict == "good":
            contact.email_status = VERIFIED
            return "stored address on own company domain, BounceBan good: kept"
        if verdict != "bad":
            contact.email_status = VERIFIED_MANUAL
            return f"stored address on own company domain, BounceBan {verdict}: kept"
        demote_to_d(contact, "no new address and BounceBan says the stored address bounces")
        return "stored address bounces: D"
    demote_to_d(contact, "no deliverable email after the waterfall")
    return "nothing deliverable: D"


def demote_after_bounce(contact: Contact) -> bool:
    """A client's send to this contact bounced: A, B or C moves to D. E and D are untouched."""
    if contact.do_not_contact or contact.tier not in REACHABLE_TIERS:
        return False
    demote_to_d(contact, "the client's outreach email bounced")
    return True


def recover(contact: Contact, new_email: str) -> Optional[str]:
    """The recover step: a new verified address puts a D contact back in its saved tier.

    Returns the restored tier, or None when there is no saved tier (the caller re-tiers).
    """
    if contact.tier != "D" or not contact.intended_tier:
        return None
    contact.tier = contact.intended_tier
    contact.intended_tier = None
    contact.work_email = new_email
    contact.email_status = VERIFIED
    contact.tier_reason = "recovered: new verified address, saved tier restored"
    return contact.tier
