"""Per-client strategies: how "good" plugs in without touching the tier rules.

A strategy supplies four things, all optional:

* ``icp_verdict`` - is this contact an ideal-client fit (company AND role)?
* ``competitor_words`` / ``vendor_words`` - deterministic Tier E rules for this client, checked
  before Claude so borderline cases do not flip from run to run.
* ``anti_icp_words`` - kinds of company the client never sells to. A match forces non-ICP
  (Tier C), even at a company that has paid the client.

Production keeps one bespoke strategy per client that needed it, plus a generic fallback that
reads the client's own written profile. The two archetypes below are fictional.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Callable, Dict, Optional, Tuple

from .models import ClientProfile, Contact

Verdict = Dict[str, object]  # {"icp": bool, "level": 1|2|3|None, "reason": str}

_STOPWORDS = {"the", "and", "for", "with", "a", "an", "of", "to", "in", "on", "at",
              "company", "companies", "client", "clients", "who", "that", "is", "are"}


def _tokens(text: str) -> set:
    return {w for w in (text or "").lower().replace("/", " ").replace(",", " ").split()
            if len(w) >= 4 and w not in _STOPWORDS}


def _company_text(c: Contact) -> str:
    return f"{c.company_name} {c.company_description}".lower()


def _first_hit(text: str, words: Tuple[str, ...]) -> Optional[str]:
    return next((w for w in words if w in text), None)


def generic_icp_verdict(contact: Contact, profile: ClientProfile) -> Verdict:
    """Fallback: match the title and company against words in the client's written profile.

    Role and company both match is level 1, one of them is level 2, neither is not ICP.
    """
    role_hit = bool(_tokens(profile.ideal_contact)) and any(
        t in contact.job_title.lower() for t in _tokens(profile.ideal_contact))
    company_hit = bool(_tokens(profile.ideal_company)) and any(
        t in _company_text(contact) for t in _tokens(profile.ideal_company))
    if role_hit and company_hit:
        return {"icp": True, "level": 1, "reason": "role and company match the client profile"}
    if role_hit or company_hit:
        part = "role" if role_hit else "company"
        return {"icp": True, "level": 2, "reason": f"{part} matches the client profile"}
    return {"icp": False, "level": None, "reason": "no match with the client profile"}


def _within_band(contact: Contact, profile: ClientProfile) -> bool:
    """Unknown headcount passes. A known one must sit inside the client's band."""
    n = contact.staff_count
    if n is None:
        return True
    if profile.staff_min is not None and n < profile.staff_min:
        return False
    return not (profile.staff_max is not None and n >= profile.staff_max)


# Fictional archetype 1: a studio that sells creative work to consumer brands.
_BRAND_LEADER = ("marketing", "creative", "brand", "content", "cmo", "head of")
_BRAND_COMPANY = ("consumer", "apparel", "beverage", "skincare", "retail", "brand")


def brand_side_verdict(contact: Contact, profile: ClientProfile) -> Verdict:
    """A marketing or creative leader at a consumer brand inside the client's size band."""
    title = contact.job_title.lower()
    if not any(w in _company_text(contact) for w in _BRAND_COMPANY):
        return {"icp": False, "level": None, "reason": "not a consumer brand"}
    if not any(w in title for w in _BRAND_LEADER):
        return {"icp": False, "level": None, "reason": "not a marketing or creative role"}
    if not _within_band(contact, profile):
        return {"icp": False, "level": None, "reason": "outside the client's size band"}
    return {"icp": True, "level": 1, "reason": "creative/marketing leader at a consumer brand"}


# Fictional archetype 2: a production company that sells to advertising agencies.
_AGENCY_ROLE = ("producer", "creative director", "art director", "head of production", "founder")
_AGENCY_COMPANY = ("agency", "advertising", "creative shop")


def agency_side_verdict(contact: Contact, profile: ClientProfile) -> Verdict:
    """A producer or creative lead at an advertising agency."""
    if not any(w in _company_text(contact) for w in _AGENCY_COMPANY):
        return {"icp": False, "level": None, "reason": "not an agency"}
    if not any(w in contact.job_title.lower() for w in _AGENCY_ROLE):
        return {"icp": False, "level": None, "reason": "not a producer or creative lead"}
    return {"icp": True, "level": 1, "reason": "producer or creative lead at an agency"}


@dataclass
class Strategy:
    """Everything that is allowed to differ between clients."""

    name: str
    icp_verdict: Callable[[Contact, ClientProfile], Verdict] = generic_icp_verdict
    competitor_words: Tuple[str, ...] = ()
    vendor_words: Tuple[str, ...] = ()
    anti_icp_words: Tuple[str, ...] = ()
    notes: Dict[str, str] = field(default_factory=dict)


STRATEGIES: Dict[str, Strategy] = {
    "generic": Strategy("generic"),
    "brand_side": Strategy(
        "brand_side",
        icp_verdict=brand_side_verdict,
        competitor_words=("video production studio", "branded video studio"),
        vendor_words=("equipment rental", "post house", "payroll", "catering"),
        anti_icp_words=("advertising agency", "pr firm", "public relations"),
    ),
    "agency_side": Strategy(
        "agency_side",
        icp_verdict=agency_side_verdict,
        competitor_words=("production company", "commercial production"),
        vendor_words=("camera rental", "grip and lighting", "insurance broker"),
        anti_icp_words=("recruiting firm",),
    ),
}


def strategy_for(profile: ClientProfile) -> Strategy:
    """The client's strategy, or the generic fallback for a client without one."""
    return STRATEGIES.get(profile.strategy, STRATEGIES["generic"])


def icp_verdict(contact: Contact, profile: ClientProfile) -> Verdict:
    """Dispatch to the client's strategy. Any error is a non-ICP verdict, never a crash."""
    try:
        return strategy_for(profile).icp_verdict(contact, profile)
    except Exception as exc:  # noqa: BLE001 - one bad plug-in must not stop a run
        return {"icp": False, "level": None, "reason": f"icp verdict error: {exc}"}


def anti_icp(contact: Contact, profile: ClientProfile) -> Optional[str]:
    """The anti-ICP word this contact's company matches, if any."""
    text = f"{_company_text(contact)} {contact.job_title.lower()}"
    return _first_hit(text, strategy_for(profile).anti_icp_words)


def competitor_or_vendor(contact: Contact, profile: ClientProfile) -> Optional[Tuple[str, str]]:
    """Deterministic competitor or vendor verdict for this client. Competitor is checked first."""
    strat = strategy_for(profile)
    text = _company_text(contact)
    hit = _first_hit(text, strat.competitor_words)
    if hit:
        return "competitor", f"sells the same thing as the client ('{hit}')"
    hit = _first_hit(text, strat.vendor_words)
    if hit:
        return "vendor", f"a supplier the client pays ('{hit}')"
    return None
