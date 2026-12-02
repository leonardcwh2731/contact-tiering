from __future__ import annotations

from conftest import TODAY, make

from contact_tiering.adapters.mock import MockDeliverability
from contact_tiering.tier_d import WaterfallOutcome, apply_waterfall, demote_after_bounce, recover
from contact_tiering.tiering import assign_tier


def test_nothing_found_goes_to_d_and_saves_the_tier():
    c = make(tier="A", work_email="tp@elsewhere.example.com")
    apply_waterfall(c, WaterfallOutcome("not_found"), MockDeliverability())
    assert (c.tier, c.intended_tier, c.rank) == ("D", "A", None)


def test_saved_tier_is_never_overwritten():
    c = make(tier="B", intended_tier="A", work_email="tp@elsewhere.example.com")
    apply_waterfall(c, WaterfallOutcome("not_found"), MockDeliverability())
    assert c.intended_tier == "A"


def test_e_wins_over_d():
    c = make(tier="E", do_not_contact=True, dnc_reason="client_dnc")
    apply_waterfall(c, WaterfallOutcome("not_found"), MockDeliverability())
    assert c.tier == "E" and c.intended_tier is None


def test_outage_writes_nothing():
    c = make(tier="B", email_status="")
    apply_waterfall(c, WaterfallOutcome("outage"), MockDeliverability())
    assert (c.tier, c.email_status) == ("B", "")


def test_former_employer_address_skips_the_rescue():
    bb = MockDeliverability({"tp@ashgrove.example.com": "good"})
    c = make(tier="B")
    apply_waterfall(c, WaterfallOutcome("not_found", stale_address=True), bb)
    assert c.tier == "D" and bb.calls == []


def test_own_domain_address_is_checked_by_bounceban():
    for verdict, tier, status in (("good", "B", "verified"), ("risky", "B", "verified (manual)"),
                                  ("outage", "B", "verified (manual)"), ("bad", "D", "not_found")):
        c = make(tier="B")
        apply_waterfall(c, WaterfallOutcome("not_found"),
                        MockDeliverability({c.work_email: verdict}))
        assert (c.tier, c.email_status) == (tier, status), verdict


def test_found_address_does_not_restore_a_saved_tier():
    c = make(tier="D", intended_tier="A")
    apply_waterfall(c, WaterfallOutcome("verified", "new@ashgrove.example.com"),
                    MockDeliverability())
    assert c.tier == "D" and c.email_status == "verified"


def test_bounce_moves_abc_to_d_only():
    c = make(tier="C")
    assert demote_after_bounce(c) and c.intended_tier == "C"
    e = make(tier="E", do_not_contact=True)
    assert not demote_after_bounce(e) and e.tier == "E"


def test_recover_restores_saved_tier():
    c = make(tier="D", intended_tier="B")
    assert recover(c, "new@ashgrove.example.com") == "B"
    assert c.intended_tier is None and c.email_status == "verified"
    assert recover(make(tier="D"), "x@y.example.com") is None


def test_retier_d_gate_spares_an_address_on_the_current_company():
    on_company = make(email_status="not_found")
    elsewhere = make(email_status="not_found", work_email="tp@old.example.com")
    assert assign_tier(on_company, TODAY)[0] == "B"
    assert assign_tier(elsewhere, TODAY)[0] == "D"
    assert assign_tier(elsewhere, TODAY, apply_unreachable_d=False)[0] == "B"
