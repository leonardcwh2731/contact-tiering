from __future__ import annotations

from conftest import TODAY, ago, make

from contact_tiering import tier_e
from contact_tiering.adapters.mock import MockTierEClassifier
from contact_tiering.ports import FirstEmail, VendorCall
from contact_tiering.tiering import assign_tier


def test_people_decisions_land_in_e():
    for reason in ("client_dnc", "wrong_linkedin", ""):
        tier, _ = assign_tier(make(do_not_contact=True, dnc_reason=reason), TODAY)
        assert tier == "E"


def test_e_beats_everything_even_a_paying_active_client():
    c = make(do_not_contact=True, dnc_reason="client_dnc", has_billing=True,
             last_interaction=ago(5))
    assert assign_tier(c, TODAY)[0] == "E"


def test_current_coworker_is_first_rule(profile):
    c = make(work_email="a@lumenreel.example.com", has_billing=True)
    assert tier_e.deterministic_reason(c, profile)[0] == "current-coworker"


def test_cold_one_sided_without_history(profile):
    c = make(engagement_shape="cold_one_sided", narrative="")
    assert tier_e.deterministic_reason(c, profile)[0] == "cold_outreach"


def test_thread_with_no_narrative_is_cold(profile):
    c = make(engagement_shape="", narrative="")
    assert tier_e.deterministic_reason(c, profile)[0] == "cold_outreach"


def test_zero_evidence_is_cold(profile):
    c = make(engagement_shape="", narrative="", last_interaction=None)
    assert tier_e.deterministic_reason(c, profile)[0] == "cold_outreach"


def test_newsletter(profile):
    c = make(engagement_shape="newsletter", narrative="Monthly newsletter")
    assert tier_e.deterministic_reason(c, profile)[0] == "newsletter"


def test_competitor_checked_before_vendor(profile):
    c = make(company_description="video production studio and equipment rental")
    assert tier_e.deterministic_reason(c, profile)[0] == "competitor"


def test_vendor_keyword(profile):
    c = make(company_description="equipment rental house")
    assert tier_e.deterministic_reason(c, profile)[0] == "vendor"


def test_real_relationship_is_never_cold(profile):
    for kw in ({"has_billing": True}, {"inbound_reply_count": 1},
               {"engagement_shape": "project_cc"}):
        c = make(narrative="", **{"engagement_shape": "cold_one_sided", **kw})
        assert tier_e.deterministic_reason(c, profile) is None


def test_one_sided_latest_with_real_history_is_left_to_claude(profile):
    c = make(engagement_shape="cold_one_sided", narrative="Did a launch film together.")
    assert tier_e.deterministic_reason(c, profile) is None


def test_already_suggested_contact_is_never_auto_e(profile):
    c = make(engagement_shape="cold_one_sided", narrative="", last_suggested=ago(10),
             dnc_reason="cold_outreach")
    assert tier_e.classify([c], profile, MockTierEClassifier()) == {}
    assert assign_tier(c, TODAY)[0] != "E"


def test_locked_contact_is_not_judged(profile):
    c = make(engagement_shape="newsletter", narrative="list", tier_locked=True)
    assert tier_e.classify([c], profile, MockTierEClassifier()) == {}


def test_claude_judges_leftovers_and_an_outage_changes_nothing(profile):
    c = make(narrative="A rival studio founder.")
    assert tier_e.classify([c], profile, MockTierEClassifier())[c.id][0] == "competitor"

    class Down:
        def classify(self, *a):
            raise RuntimeError("timeout")

    assert tier_e.classify([c], profile, Down()) == {}


class _Reader:
    def __init__(self, email):
        self.email = email

    def first_email(self, client, contact):
        return self.email


class _Judge:
    def __init__(self, call, direction="client_pays_contact"):
        self.call, self.direction = call, direction

    def judge(self, *a):
        return self.call

    def who_pays(self, *a):
        return self.direction


EMAIL = FirstEmail("tp@ashgrove.example.com", "ops@lumenreel.example.com", "s", "our rates")


def test_first_email_vendor_needs_vendor_same_person_and_client_pays(profile):
    c = make()
    yes = tier_e.first_email_vendors([c], profile, _Reader(EMAIL),
                                     _Judge(VendorCall("vendor", "yes")))
    assert yes[c.id][0] == "vendor"
    other = tier_e.first_email_vendors([c], profile, _Reader(EMAIL),
                                       _Judge(VendorCall("vendor", "no")))
    assert other == {}
    buyer = tier_e.first_email_vendors([c], profile, _Reader(EMAIL),
                                       _Judge(VendorCall("vendor", "yes"), "contact_pays_client"))
    assert buyer == {}


def test_first_email_second_pass_failure_acts_on_nobody(profile):
    class Broken(_Judge):
        def who_pays(self, *a):
            raise RuntimeError("down")

    out = tier_e.first_email_vendors([make()], profile, _Reader(EMAIL),
                                     Broken(VendorCall("vendor", "yes")))
    assert out == {}
