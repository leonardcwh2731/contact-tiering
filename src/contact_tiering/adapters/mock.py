"""Rule-based stand-ins for Claude, Gmail and BounceBan. The default for the demo and tests.

They are deliberately simple, and one of them is deliberately wrong in the same way the real
first pass was: it treats any first email that mentions a quote as a vendor, so the second
"who pays whom" pass has something to catch.
"""

from __future__ import annotations

from typing import Dict, List, Optional

from ..evidence import domain_of
from ..models import ClientProfile, Contact
from ..ports import FirstEmail, TierEVerdict, VendorCall


class MockTierEClassifier:
    """Keyword version of the Claude Haiku Tier E judgement."""

    RULES = (
        ("competitor", ("sells the same", "rival studio")),
        ("vendor", ("supplies the client", "invoices the client")),
        ("cold_outreach", ("never replied", "pitched once")),
        ("newsletter", ("mailing list",)),
    )

    def classify(self, profile: ClientProfile, contacts: List[Contact]) -> Dict[str, TierEVerdict]:
        """Return a verdict only for positive matches."""
        out: Dict[str, TierEVerdict] = {}
        for c in contacts:
            if c.engagement_shape == "vendor_serves_client":
                out[c.id] = TierEVerdict("vendor", "mock Claude: they serve the client")
                continue
            text = c.narrative.lower()
            for reason, words in self.RULES:
                if any(w in text for w in words):
                    out[c.id] = TierEVerdict(reason, f"mock Claude: narrative says '{words[0]}'")
                    break
        return out


class MockActiveClientJudge:
    """Keyword version of the Claude Haiku 're-contacted client' check."""

    def still_active(self, contact: Contact) -> Optional[bool]:
        """True on live-work words, False on win-back words, None when unclear."""
        text = contact.narrative.lower()
        if any(w in text for w in ("current project", "invoicing this month", "in production")):
            return True
        if any(w in text for w in ("checking in", "win back", "catch up")):
            return False
        return None


class MockFirstEmailReader:
    """Reads first emails from the sample fixture instead of Gmail."""

    def __init__(self, emails: Dict[str, dict]) -> None:
        self.emails = emails

    def first_email(self, client: ClientProfile, contact: Contact) -> Optional[FirstEmail]:
        """The fixture's earliest message for this contact, if any."""
        e = self.emails.get(contact.id)
        return FirstEmail(**e) if e else None


class MockVendorJudge:
    """Keyword version of the two Claude Sonnet passes over the first email."""

    PITCH = ("our services", "available for hire", "our rates", "rental packages")
    JOB = ("booking you", "call sheet", "purchase order", "quote")

    def judge(self, client: ClientProfile, contact: Contact, email: FirstEmail) -> VendorCall:
        """Vendor when the contact pitched, or the first email looks like giving them a job."""
        body = email.body.lower()
        known = {a.lower() for a in (contact.work_email, contact.previous_work_email) if a}
        same = "yes" if known & {email.sender.lower(), email.to.lower()} else "no"
        from_contact = domain_of(email.sender) != domain_of(client.client_email)
        if from_contact and any(w in body for w in self.PITCH):
            return VendorCall("vendor", same, "contact pitched their services")
        if any(w in body for w in self.JOB):
            return VendorCall("vendor", same, "first email arranges paid work")
        return VendorCall("not_vendor", same, "no sign the client pays them")

    def who_pays(self, client: ClientProfile, contact: Contact, reason: str) -> str:
        """The contact pays the client when the history says they commission the client."""
        if "commissions the client" in contact.narrative.lower():
            return "contact_pays_client"
        return "client_pays_contact"


class MockDeliverability:
    """Fixture-driven BounceBan stand-in: good | risky | bad | outage."""

    def __init__(self, verdicts: Optional[Dict[str, str]] = None) -> None:
        self.verdicts = verdicts or {}
        self.calls: List[str] = []

    def verify(self, email: str) -> str:
        """Default 'risky' (inconclusive) for an address the fixture does not list."""
        self.calls.append(email)
        return self.verdicts.get(email.lower(), "risky")
