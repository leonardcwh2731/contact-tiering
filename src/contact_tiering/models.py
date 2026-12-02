"""Flat data types shared by every tiering step."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from typing import Any, Dict, List, Optional

TIERS = ("A", "B", "C", "D", "E")
REACHABLE_TIERS = ("A", "B", "C")

# Email statuses that count as sendable. "verified (manual)" means we vouch for the address
# (for example it sits on the contact's own company domain) rather than a provider confirming it.
VERIFIED = "verified"
VERIFIED_MANUAL = "verified (manual)"
NOT_FOUND = "not_found"
SENDABLE_STATUSES = (VERIFIED, VERIFIED_MANUAL)


@dataclass
class Project:
    """One project mentioned in the relationship history."""

    name: str
    notes: str = ""
    calendar_only: bool = False  # a meeting proves the contact is not cold, not that they paid


@dataclass
class Contact:
    """One person in one client's network.

    Only the fields tiering reads. In production these columns are written by earlier steps:
    inbox mining, LinkedIn enrichment and relationship extraction (Claude Haiku).
    """

    id: str
    full_name: str
    job_title: str = ""
    company_name: str = ""
    company_domain: str = ""
    company_description: str = ""
    staff_count: Optional[int] = None
    work_email: str = ""
    previous_work_email: str = ""
    # The company where the shared history (and any client evidence) happened.
    last_touch_company: str = ""
    last_interaction: Optional[date] = None
    # What extraction read from the threads.
    # newsletter | cold_one_sided | vendor_serves_client | project_cc | two_way
    engagement_shape: str = ""
    narrative: str = ""
    inbound_reply_count: Optional[int] = None
    has_billing: bool = False
    revenue_total: float = 0.0
    projects: List[Project] = field(default_factory=list)
    # Operator and client decisions.
    do_not_contact: bool = False
    dnc_reason: str = ""  # client_dnc | wrong_linkedin | newsletter | cold_outreach | ...
    tier_locked: bool = False
    relationship_lock: str = ""  # client | prospect | connector, pinned by the operator
    icp_locked: Optional[bool] = None  # the operator's own ICP verdict, when pinned
    last_suggested: Optional[date] = None
    important: bool = False
    relationship_quality: Optional[float] = None  # 0-100, scored by Claude Haiku upstream
    # Reachability.
    email_status: str = ""
    # Outputs.
    icp: bool = False
    icp_reason: str = ""
    tier: Optional[str] = None
    intended_tier: Optional[str] = None
    tier_reason: str = ""
    rank: Optional[int] = None
    extra: Dict[str, Any] = field(default_factory=dict)


@dataclass
class ClientProfile:
    """What one client sells and who they want to sell to."""

    client_id: str
    client_email: str
    company_name: str
    sells: str
    ideal_company: str
    ideal_contact: str
    strategy: str = "generic"
    staff_min: Optional[int] = None
    staff_max: Optional[int] = None
    # Per-client switch: lapsed clients keep Tier A ("Tier A means has paid us").
    past_clients_stay_tier_a: bool = False
