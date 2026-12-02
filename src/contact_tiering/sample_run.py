"""Run the whole pipeline over the sample roster with mock services (no keys, no network)."""

from __future__ import annotations

from typing import Dict, List

from . import ranking, tier_d
from .adapters.mock import (
    MockActiveClientJudge,
    MockDeliverability,
    MockFirstEmailReader,
    MockTierEClassifier,
    MockVendorJudge,
)
from .fixtures import Sample
from .models import Contact
from .pipeline import Services, run_onboarding


def mock_services(sample: Sample) -> Services:
    """The default services: rule-based stand-ins for Claude, Gmail and BounceBan."""
    return Services(
        tier_e=MockTierEClassifier(),
        active_client=MockActiveClientJudge(),
        deliverability=MockDeliverability(sample.bounceban),
        first_email=MockFirstEmailReader(sample.first_emails),
        vendor_judge=MockVendorJudge(),
    )


def run_sample(sample: Sample) -> Dict[str, List[Contact]]:
    """Onboard each fictional client, then replay the later events: a bounce and a recovery."""
    svc = mock_services(sample)
    by_client: Dict[str, List[Contact]] = {}
    for c in sample.contacts:
        by_client.setdefault(sample.client_of[c.id], []).append(c)
    for client_id, roster in by_client.items():
        run_onboarding(roster, sample.clients[client_id], svc, sample.waterfall, sample.today)
        for c in roster:
            if c.id in sample.bounced:
                tier_d.demote_after_bounce(c)
            if c.id in sample.recovered:
                tier_d.recover(c, sample.recovered[c.id])
        ranking.compress(roster)
    return by_client
