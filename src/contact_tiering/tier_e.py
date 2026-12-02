"""Tier E: people the client should never be asked to contact.

Two sources put a contact in E:

* **Decisions by people** (``do_not_contact`` is set): the client reports a bad contact or taps
  "do not contact" in a digest (``client_dnc``), the client flags a wrong LinkedIn match and no
  replacement is found (``wrong_linkedin``), or the operator sets E by hand.
* **The automatic gate** (this module), which only ever proposes one of five reasons:
  ``current-coworker``, ``cold_outreach``, ``newsletter``, ``competitor``, ``vendor``.

Rules run first so borderline cases give the same answer every run. Claude Haiku judges only
the contacts the rules could not settle. At onboarding a stricter vendor check reads the first
email with each remaining contact (Claude Sonnet, two passes).
"""

from __future__ import annotations

from typing import Dict, List, Optional, Tuple

from . import strategies
from .evidence import domain_of
from .models import ClientProfile, Contact
from .ports import FirstEmailReader, TierEClassifier, VendorJudge

AUTO_REASONS = ("current-coworker", "cold_outreach", "newsletter", "competitor", "vendor")
LLM_REASONS = ("newsletter", "cold_outreach", "vendor", "competitor")
PEOPLE_REASONS = ("client_dnc", "wrong_linkedin")

Found = Dict[str, Tuple[str, str]]  # contact id -> (reason, why)


def real_relationship(contact: Contact) -> bool:
    """Hard facts that mean a contact is never cold: a genuine reply, a project, billing,
    or being copied on a project thread."""
    replied = isinstance(contact.inbound_reply_count, int) and contact.inbound_reply_count >= 1
    return (replied or bool(contact.projects) or contact.has_billing
            or contact.engagement_shape == "project_cc")


def deterministic_reason(contact: Contact, profile: ClientProfile) -> Optional[Tuple[str, str]]:
    """The rules-first Tier E reason, or None when the rules cannot decide.

    Order (first match wins): current coworker, then the real-relationship guard, then cold
    outreach, newsletter, competitor, vendor. Cold and newsletter are screened before
    competitor and vendor, so those two buckets only hold real relationships.
    """
    own = domain_of(profile.client_email)
    if own and domain_of(contact.work_email) == own:
        return "current-coworker", f"works at the client's own company ({own})"
    if real_relationship(contact):
        return None
    shape = contact.engagement_shape
    had_thread = contact.last_interaction is not None
    if shape == "cold_one_sided" and contact.narrative:
        return None  # the latest touch was one-sided, but the history may be real: Claude decides
    if shape == "cold_one_sided" or (had_thread and not contact.narrative):
        return "cold_outreach", "one-sided thread with no genuine reply"
    if not had_thread and not contact.narrative and not shape:
        return "cold_outreach", "no thread, no meeting, no history at all"
    if shape == "newsletter":
        return "newsletter", "only ever a one-way broadcast"
    return strategies.competitor_or_vendor(contact, profile)


def eligible_for_auto_e(contact: Contact) -> bool:
    """Who the automatic gate may judge.

    Never a contact the operator locked, one already marked do-not-contact, or one the client
    has already been shown in a digest (moving them to E would contradict what they were sent).
    """
    return not contact.tier_locked and not contact.do_not_contact and contact.last_suggested is None


def classify(contacts: List[Contact], profile: ClientProfile,
             classifier: TierEClassifier) -> Found:
    """Rules first, then Claude Haiku on the leftovers. Returns only positive verdicts."""
    found: Found = {}
    leftovers: List[Contact] = []
    for c in contacts:
        if not eligible_for_auto_e(c):
            continue
        hit = deterministic_reason(c, profile)
        if hit:
            found[c.id] = hit
        elif real_relationship(c):
            continue
        elif c.dnc_reason in LLM_REASONS:
            found[c.id] = (c.dnc_reason, "earlier Claude verdict kept, not re-asked")
        else:
            leftovers.append(c)
    if leftovers:
        try:
            verdicts = classifier.classify(profile, leftovers)
        except Exception:  # noqa: BLE001 - an outage leaves contacts in their normal tier
            verdicts = {}
        for cid, v in verdicts.items():
            if v.reason in LLM_REASONS:
                found[cid] = (v.reason, v.why or "Claude verdict")
    return found


def first_email_vendors(contacts: List[Contact], profile: ClientProfile,
                        reader: FirstEmailReader, judge: VendorJudge) -> Found:
    """Onboarding-only vendor check from the first email.

    A vendor cold-pitched the client for work, or the client's first email gave them a job.
    Counts only when the first pass says vendor, the email is with the same person as the card,
    and a second pass confirms the client pays the contact. Any failure finds nobody.
    """
    first_pass: Found = {}
    for c in contacts:
        try:
            email = reader.first_email(profile, c)
            if email is None:
                continue
            call = judge.judge(profile, c, email)
        except Exception:  # noqa: BLE001
            continue
        if call.verdict == "vendor" and call.same_person == "yes":
            first_pass[c.id] = ("vendor", "first email: " + call.reason)
    by_id = {c.id: c for c in contacts}
    confirmed: Found = {}
    for cid, (reason, why) in first_pass.items():
        try:
            direction = judge.who_pays(profile, by_id[cid], why)
        except Exception:  # noqa: BLE001 - unproven means act on nobody
            return {}
        if direction == "client_pays_contact":
            confirmed[cid] = (reason, why)
    return confirmed
