"""Client evidence: did this person's company actually pay the client?

Evidence decides A (client) versus B (prospect) for an ideal-client fit. Three kinds count:
a billing relationship, confirmed revenue, or a project that was DELIVERED (not just quoted).
Evidence belongs to the company where it was earned, so it does not follow a person who moved.
"""

from __future__ import annotations

from typing import Iterable, Optional, Set

from .models import Contact, Project

# A personal mailbox says nothing about an employer.
FREE_MAIL_DOMAINS = frozenset({
    "gmail.com", "yahoo.com", "hotmail.com", "outlook.com", "icloud.com", "me.com",
    "mac.com", "aol.com", "msn.com", "live.com", "ymail.com", "googlemail.com",
    "proton.me", "protonmail.com", "comcast.net", "verizon.net", "att.net",
})

# Wordings that mean the work never happened. Checked first.
NOT_DONE = (
    "no execution documented", "no completion documented", "never executed", "not executed",
    "did not proceed", "did not move forward", "outcome unclear", "status unclear",
    "under review", "proposal stage", "planning stage", "no award",
)
# Pre-sale wordings: a quote is not a client.
QUOTED = ("estimate", "quote", "quoted", "pricing", "proposal", "pitch", "treatment", "bid", "rfp")
# Delivery wordings.
DELIVERED = (
    "delivered", "delivery", "deliverable", "shipped", "handoff", "shoot", "post-production",
    "editing", "launched", "aired", "published", "won", "award", "invoice", "invoiced", "paid",
    "contract signed", "signed contract", "signed agreement", "signed sow", "kickoff completed",
)
# When a history mentions both a pitch and production words, only a hard marker wins.
COMPLETION = (
    "delivered", "shipped", "launched", "aired", "published", "won", "award", "invoice",
    "invoiced", "paid", "contract signed", "signed contract", "signed agreement", "signed sow",
    "kickoff completed",
)
CLOSE_PHRASES = ("contract signed", "signed contract", "signed agreement", "signed sow",
                 "kickoff completed")
CLOSE_NEGATORS = ("no ", "not ", "without ", "never ", "unsigned", "pending ", "awaiting ")
ABANDONED = ("never started", "never began", "project never", "did not start", "cancelled before")


def domain_of(email: str) -> str:
    """The domain part of an address, lower-cased; '' for a free-mail or blank address."""
    e = (email or "").strip().lower()
    if "@" not in e:
        return ""
    dom = e.split("@", 1)[1]
    return "" if dom in FREE_MAIL_DOMAINS else dom


def _norm(name: str) -> str:
    return " ".join((name or "").lower().split())


def moved_company(contact: Contact) -> bool:
    """True when the history was earned at a different company from the current one."""
    cur, past = _norm(contact.company_name), _norm(contact.last_touch_company)
    return bool(cur and past and cur != past)


def _close_is_negated(blob: str) -> bool:
    """True when every close phrase in the text is negated within its own sentence."""
    found = False
    for phrase in CLOSE_PHRASES:
        start = 0
        while True:
            i = blob.find(phrase, start)
            if i < 0:
                break
            found = True
            head = blob[max(0, i - 46):i]
            cut = max(head.rfind("."), head.rfind(";"))
            if cut >= 0:
                head = head[cut + 1:]
            if not any(neg in head for neg in CLOSE_NEGATORS):
                return False
            start = i + len(phrase)
    return found


def project_is_delivered(project: Project) -> bool:
    """True only for delivered work. Quoted, pitched or abandoned work is not client evidence."""
    if project.calendar_only:
        return False
    blob = f"{project.name} {project.notes}".lower()
    if not blob.strip() or any(k in blob for k in ABANDONED):
        return False
    live_close = any(p in blob for p in CLOSE_PHRASES) and not _close_is_negated(blob)
    if not live_close and any(k in blob for k in NOT_DONE):
        return False
    if _close_is_negated(blob):
        return False
    delivered = any(k in blob for k in DELIVERED)
    quoted = any(k in blob for k in QUOTED)
    if delivered and not quoted:
        return True
    if delivered and quoted:
        return any(k in blob for k in COMPLETION)
    return False


def primary_evidence(contact: Contact) -> bool:
    """Billing, revenue or a delivered project in this person's own threads.

    Ignored when the person has since moved company: the evidence belongs to the old employer.
    """
    if moved_company(contact):
        return False
    return (contact.has_billing or contact.revenue_total > 0
            or any(project_is_delivered(p) for p in contact.projects))


def has_client_evidence(contact: Contact) -> bool:
    """Primary evidence, or the current company is already a paying client (account-wide)."""
    return bool(contact.extra.get("account_client")) or primary_evidence(contact)


def current_domain(contact: Contact) -> str:
    """The domain of where the person works now."""
    return domain_of(contact.work_email)


def client_domains(contacts: Iterable[Contact]) -> Set[str]:
    """Company domains that have paid the client, from primary evidence only.

    A company is a client, not just one inbox: everyone now at a paying company is treated as a
    client too. Only primary evidence seeds the set, so one conferred client cannot seed others.
    """
    out: Set[str] = set()
    for c in contacts:
        if primary_evidence(c):
            d = current_domain(c) or domain_of(c.previous_work_email)
            if d:
                out.add(d)
    return out


def email_on_current_company(contact: Contact) -> Optional[str]:
    """The stored address whose domain matches the current company domain, if any.

    Such a person is reachable at that address right now, even if a later lookup failed.
    """
    target = (contact.company_domain or "").strip().lower()
    if not target:
        return None
    for addr in (contact.work_email, contact.previous_work_email):
        if domain_of(addr) == target:
            return addr
    return None
