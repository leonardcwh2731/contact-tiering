from __future__ import annotations

from conftest import TODAY, ago, make

from contact_tiering import evidence, strategies
from contact_tiering.adapters.mock import (
    MockActiveClientJudge,
    MockDeliverability,
    MockTierEClassifier,
)
from contact_tiering.models import Project
from contact_tiering.pipeline import Services, decide_icp, tier_working_list
from contact_tiering.tiering import CLIENT_ACTIVE_DAYS, apply_operator_lock, assign_tier


def test_not_icp_is_connector():
    assert assign_tier(make(icp=False), TODAY)[0] == "C"


def test_icp_without_evidence_is_prospect():
    assert assign_tier(make(), TODAY)[0] == "B"


def test_active_client_is_a_and_183_day_boundary():
    assert CLIENT_ACTIVE_DAYS == 183
    assert assign_tier(make(has_billing=True, last_interaction=ago(183)), TODAY)[0] == "A"
    assert assign_tier(make(has_billing=True, last_interaction=ago(184)), TODAY)[0] == "B"


def test_no_interaction_date_does_not_demote():
    assert assign_tier(make(has_billing=True, last_interaction=None), TODAY)[0] == "A"


def test_per_client_switch_keeps_past_clients_in_a():
    c = make(revenue_total=5000.0, last_interaction=ago(900))
    assert assign_tier(c, TODAY, stay_tier_a=True)[0] == "A"


def test_evidence_from_a_company_they_left_does_not_count():
    c = make(has_billing=True, last_touch_company="Old Employer Inc", last_interaction=ago(10))
    assert not evidence.has_client_evidence(c)
    assert assign_tier(c, TODAY)[0] == "B"


def test_delivered_versus_quoted_projects():
    assert evidence.project_is_delivered(Project("Film", "final cut delivered"))
    assert not evidence.project_is_delivered(Project("Pitch", "estimate sent"))
    assert not evidence.project_is_delivered(Project("Deal", "no contract signed"))
    assert evidence.project_is_delivered(Project("Retainer", "pitch first, then contract signed"))
    assert not evidence.project_is_delivered(Project("Meeting", "intro call", calendar_only=True))
    assert not evidence.project_is_delivered(Project("Deal", "agreement signed, never started"))


def test_account_wide_client_status(profile):
    payer = make(id="p", has_billing=True, last_interaction=ago(300))
    colleague = make(id="q", job_title="Office Manager", work_email="om@ashgrove.example.com",
                     last_interaction=ago(20), narrative="Current project in production.")
    decide_icp([payer, colleague], profile)
    assert colleague.icp and colleague.extra["account_client"]
    assert assign_tier(colleague, TODAY)[0] == "A"


def test_anti_icp_beats_billing(profile):
    c = make(company_description="advertising agency", has_billing=True)
    decide_icp([c], profile)
    assert not c.icp and assign_tier(c, TODAY)[0] == "C"


def test_operator_icp_pin_wins_over_strategy(profile):
    c = make(icp_locked=False)
    decide_icp([c], profile)
    assert c.icp is False


def test_relationship_lock_honoured_but_not_over_d_e_or_a_move():
    assert apply_operator_lock(make(relationship_lock="prospect"), "A", "r")[0] == "B"
    assert apply_operator_lock(make(relationship_lock="client"), "D", "r")[0] == "D"
    moved = make(relationship_lock="client", last_touch_company="Old Co")
    assert apply_operator_lock(moved, "C", "r")[0] == "C"


def test_recently_recontacted_client_needs_live_work(profile):
    svc = Services(MockTierEClassifier(), MockActiveClientJudge(), MockDeliverability())
    live = make(id="l", has_billing=True, last_interaction=ago(30),
                narrative="Current project in production.")
    lapsed = make(id="z", has_billing=True, last_interaction=ago(30),
                  narrative="Checking in to win back.")
    unclear = make(id="u", has_billing=True, last_interaction=ago(30), narrative="Hello.")
    tier_working_list([live, lapsed, unclear], profile, svc, TODAY)
    assert (live.tier, lapsed.tier, unclear.tier) == ("A", "B", "B")


def test_strategy_errors_become_non_icp(profile):
    strategies.STRATEGIES["broken"] = strategies.Strategy("broken", icp_verdict=lambda c, p: 1 / 0)
    profile.strategy = "broken"
    assert strategies.icp_verdict(make(), profile)["icp"] is False
    del strategies.STRATEGIES["broken"]


def test_generic_fallback_reads_the_written_profile(profile):
    profile.strategy = "generic"
    profile.ideal_contact, profile.ideal_company = "founder", "fintech"
    both = make(job_title="Founder", company_description="fintech startup")
    one = make(job_title="Analyst", company_description="fintech startup")
    none = make(job_title="Analyst", company_description="coffee shop")
    assert strategies.icp_verdict(both, profile)["level"] == 1
    assert strategies.icp_verdict(one, profile)["level"] == 2
    assert strategies.icp_verdict(none, profile)["icp"] is False
