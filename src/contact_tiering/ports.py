"""Small interfaces for every outside service. Mocks are the default; real adapters are optional."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List, Optional, Protocol

from .models import ClientProfile, Contact


@dataclass
class TierEVerdict:
    """One Claude verdict on a contact the rules could not settle."""

    reason: Optional[str]  # newsletter | cold_outreach | vendor | competitor | None
    why: str = ""


@dataclass
class FirstEmail:
    """The earliest message between the client's team and the contact (held in memory only)."""

    sender: str
    to: str
    subject: str
    body: str
    date: str = ""


@dataclass
class VendorCall:
    """First-email vendor verdict: vendor | not_vendor | unclear, plus an identity check."""

    verdict: str
    same_person: str  # yes | no | unclear
    reason: str = ""


class TierEClassifier(Protocol):
    """Judges leftover contacts against the four Tier E reasons (Claude Haiku in production)."""

    def classify(self, profile: ClientProfile, contacts: List[Contact]) -> Dict[str, TierEVerdict]:
        """Return a verdict per contact id. A missing id means 'not Tier E'."""
        ...


class FirstEmailReader(Protocol):
    """Reads the earliest message with a contact from the client's mailbox (Gmail, read-only)."""

    def first_email(self, client: ClientProfile, contact: Contact) -> Optional[FirstEmail]:
        """The earliest non-draft message, or None."""
        ...


class VendorJudge(Protocol):
    """Two questions about the first email (Claude Sonnet in production)."""

    def judge(self, client: ClientProfile, contact: Contact, email: FirstEmail) -> VendorCall:
        """Is the contact a vendor, and is the email with the same person as the card?"""
        ...

    def who_pays(self, client: ClientProfile, contact: Contact, reason: str) -> str:
        """client_pays_contact | contact_pays_client | neither."""
        ...


class ActiveClientJudge(Protocol):
    """Is a recently re-contacted client still paying, or being won back (Claude Haiku)?"""

    def still_active(self, contact: Contact) -> Optional[bool]:
        """True = active paid work now. False or None (unclear) = a lapsed client."""
        ...


class Deliverability(Protocol):
    """Does an address deliver? BounceBan in production."""

    def verify(self, email: str) -> str:
        """good | risky | bad | outage."""
        ...
