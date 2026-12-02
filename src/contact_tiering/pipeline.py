"""The onboarding run: Tier E gate, ideal-client split into A/B/C, email waterfall (D), rank.

Precedence is E, then D, then A/B/C. The steps run in a slightly different order for one
reason: the waterfall needs to know which A/B/C tier to save in ``intended_tier`` before it
moves an unreachable contact to D, so the A/B/C verdict is computed first.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import Dict, List, Optional

from . import evidence, ranking, strategies, tier_d, tier_e, tiering
from .models import ClientProfile, Contact
from .ports import (
    ActiveClientJudge,
    Deliverability,
    FirstEmailReader,
    TierEClassifier,
    VendorJudge,
)


@dataclass
class Services:
    """The outside services one run uses. Pass mocks for demos and tests."""

    tier_e: TierEClassifier
    active_client: ActiveClientJudge
    deliverability: Deliverability
    first_email: Optional[FirstEmailReader] = None
    vendor_judge: Optional[VendorJudge] = None


def clear_stale_auto_reasons(contacts: List[Contact]) -> int:
    """An already-suggested contact must not be pushed into E by an old automatic reason."""
    n = 0
    for c in contacts:
        if c.last_suggested is not None and not c.do_not_contact and c.dnc_reason in (
                tier_e.LLM_REASONS):
            c.dnc_reason = ""
            n += 1
    return n


def run_tier_e_gate(contacts: List[Contact], profile: ClientProfile, svc: Services,
                    *, first_email_check: bool = True) -> Dict[str, str]:
    """Stamp a Tier E reason on every contact the gate catches. Returns id -> reason."""
    clear_stale_auto_reasons(contacts)
    found = tier_e.classify(contacts, profile, svc.tier_e)
    if first_email_check and svc.first_email and svc.vendor_judge:
        todo = [c for c in contacts if tier_e.eligible_for_auto_e(c) and c.id not in found]
        found.update(tier_e.first_email_vendors(todo, profile, svc.first_email, svc.vendor_judge))
    for c in contacts:
        if c.id in found:
            c.dnc_reason, why = found[c.id]
            c.extra["e_why"] = why
            c.do_not_contact = True
    return {cid: reason for cid, (reason, _w) in found.items()}


def decide_icp(contacts: List[Contact], profile: ClientProfile) -> None:
    """Set ``icp`` on every contact heading for A/B/C, judged on the CURRENT company.

    Order: an operator-pinned verdict, then the client's anti-ICP list (beats everything,
    including a company that has paid the client), then account-wide client status, then the
    client's strategy.
    """
    paying = evidence.client_domains(contacts)
    for c in contacts:
        if c.do_not_contact:
            continue
        if c.icp_locked is not None:
            c.icp, c.icp_reason = c.icp_locked, "pinned by the operator"
            continue
        anti = strategies.anti_icp(c, profile)
        if anti:
            c.icp, c.icp_reason = False, f"anti-ICP: the client does not sell to '{anti}'"
            continue
        dom = evidence.current_domain(c)
        if dom and dom in paying:
            c.extra["account_client"] = True
            c.icp, c.icp_reason = True, f"works at a company that has paid the client ({dom})"
            continue
        v = strategies.icp_verdict(c, profile)
        c.icp, c.icp_reason = bool(v["icp"]), str(v["reason"])


def tier_working_list(contacts: List[Contact], profile: ClientProfile, svc: Services,
                      today: date) -> None:
    """A/B/C (and E) for every contact, before any reachability is known."""
    for c in contacts:
        tier, reason = tiering.assign_tier(c, today, apply_unreachable_d=False,
                                           stay_tier_a=profile.past_clients_stay_tier_a)
        days = tiering.days_silent(c, today)
        if tier == "A" and days is not None and days <= tiering.CLIENT_ACTIVE_DAYS:
            try:
                active = svc.active_client.still_active(c)
            except Exception:  # noqa: BLE001 - unclear means lapsed
                active = None
            if active is not True:
                tier, reason = "B", "lapsed client: recent emails are a win-back, not paid work"
        c.tier, c.tier_reason = tiering.apply_operator_lock(c, tier, reason)


def run_onboarding(contacts: List[Contact], profile: ClientProfile, svc: Services,
                   waterfall: Dict[str, tier_d.WaterfallOutcome], today: date) -> List[Contact]:
    """Tier E gate, ICP, A/B/C, email waterfall, then the gapless rank."""
    run_tier_e_gate(contacts, profile, svc)
    decide_icp(contacts, profile)
    tier_working_list(contacts, profile, svc, today)
    for c in contacts:
        outcome = waterfall.get(c.id)
        if outcome is not None:
            c.extra["waterfall"] = tier_d.apply_waterfall(c, outcome, svc.deliverability)
    ranking.compress(contacts)
    return contacts


def retier(contacts: List[Contact], profile: ClientProfile, today: date) -> None:
    """A later re-tier, after the waterfall has run: the D check is back on."""
    for c in contacts:
        tier, reason = tiering.assign_tier(c, today, apply_unreachable_d=True,
                                           stay_tier_a=profile.past_clients_stay_tier_a)
        c.tier, c.tier_reason = tiering.apply_operator_lock(c, tier, reason)
    ranking.compress(contacts)
