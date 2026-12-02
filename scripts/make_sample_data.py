"""Regenerate data/sample/ with a synthetic roster that exercises every tiering rule.

Names come from Faker with a fixed seed. Companies and clients are fictional; every address is
on an ``.example.com`` domain. Each contact carries the scenario it tests and the tier the
production rules should give it, so the demo and the tests can check themselves.
"""

from __future__ import annotations

import json
from datetime import date, timedelta
from pathlib import Path

from faker import Faker

OUT = Path(__file__).resolve().parent.parent / "data" / "sample"
TODAY = date(2026, 12, 1)
fake = Faker()
Faker.seed(7)

CLIENTS = [
    {"client_id": "lumen", "client_email": "ops@lumenreel.example.com",
     "company_name": "Lumen Reel Studio (fictional)", "strategy": "brand_side",
     "sells": "Branded video and short films for consumer brands.",
     "ideal_company": "Mid-market consumer brands with an in-house marketing team.",
     "ideal_contact": "Marketing, brand and creative leaders.",
     "staff_min": 100, "staff_max": 2000, "past_clients_stay_tier_a": False},
    {"client_id": "northgate", "client_email": "studio@northgate.example.com",
     "company_name": "Northgate Productions (fictional)", "strategy": "agency_side",
     "sells": "Commercial production services for advertising agencies.",
     "ideal_company": "Advertising and creative agencies.",
     "ideal_contact": "Producers and creative directors.",
     "staff_min": None, "staff_max": None, "past_clients_stay_tier_a": True},
    {"client_id": "fieldnote", "client_email": "hello@fieldnote.example.com",
     "company_name": "Fieldnote Research (fictional)", "strategy": "generic",
     "sells": "Customer research for software companies.",
     "ideal_company": "fintech and software startups",
     "ideal_contact": "founder and product leads",
     "staff_min": None, "staff_max": None, "past_clients_stay_tier_a": False},
]

_HEADS = ("Stone", "Harbor", "Fern", "Willow", "Copper", "Maple", "Silver", "Cedar", "Juniper",
          "Larch", "Birch", "Aspen", "Summit", "Tide", "Ember", "Meadow", "Quarry", "Linden",
          "Orchard", "Pebble")
_TAILS = ("bridge", "thread", "way", "glen", "crest", "field", "brook", "haven", "wood", "row")
_KINDS = (("consumer skincare brand", "Skincare"), ("consumer apparel brand", "Apparel"),
          ("consumer beverage brand", "Beverage"), ("consumer outdoor gear brand", "Outdoor"))
_used = set()


def _fresh(prefix: str, kind: str, suffix: str, staff: int):
    """A fictional company no other contact shares, so account-wide client status stays put."""
    i = len(_used)
    while True:
        head, tail = _HEADS[i % len(_HEADS)], _TAILS[(i // len(_HEADS)) % len(_TAILS)]
        label = f"{prefix}{head}{tail}".lower()
        if label not in _used:
            _used.add(label)
            return (kind, f"{prefix}{head}{tail} {suffix}".strip(), label, staff)
        i += 1


def brand():
    kind, suffix = _KINDS[len(_used) % len(_KINDS)]
    return _fresh("", kind, suffix, 450)


def agency():
    return _fresh("", "independent advertising agency", "Agency", 120)


SHARED = ("consumer beverage brand", "Fernway Beverage", "fernway", 600)

contacts = []
emails = {}
bounceban = {}
waterfall = {}
events = {"bounced": [], "recovered": {}}


def days_ago(n):
    return (TODAY - timedelta(days=n)).isoformat() if n is not None else None


def add(client, scenario, expect, *, title="Marketing Director", company=None, shape="two_way",
        narrative="Worked together on several shoots; warm two-way thread.", last=90,
        wf="verified", **kw):
    """Add one contact. ``company`` is (description, name, domain label, staff)."""
    n = len(contacts) + 1
    cid = f"c{n:02d}"
    first, last_name = fake.first_name(), fake.last_name()
    desc, cname, dom, staff = company or brand()
    local = f"{first}.{last_name}".lower().replace("'", "")
    row = {
        "id": cid, "client_id": client, "scenario": scenario, "expected_tier": expect,
        "full_name": f"{first} {last_name}", "job_title": title, "company_name": cname,
        "company_domain": f"{dom}.example.com", "company_description": desc, "staff_count": staff,
        "work_email": f"{local}@{dom}.example.com", "last_touch_company": cname,
        "last_interaction": days_ago(last), "engagement_shape": shape, "narrative": narrative,
        "relationship_quality": round(40 + (n * 37) % 60, 1),
    }
    row.update(kw)
    contacts.append(row)
    if wf is not None:
        waterfall[cid] = wf if isinstance(wf, dict) else {"status": wf}
    return row


# ---- Tier E: decisions by people ----------------------------------------------------------
add("lumen", "Client reported a bad contact", "E", do_not_contact=True, dnc_reason="client_dnc")
add("lumen", "Wrong LinkedIn match, no replacement", "E", do_not_contact=True,
    dnc_reason="wrong_linkedin")
add("lumen", "Operator set Tier E by hand", "E", do_not_contact=True)
# ---- Tier E: the automatic gate, rules first ----------------------------------------------
r = add("lumen", "Current coworker at the client", "E", title="Producer",
        company=("branded video studio", "Lumen Reel Studio", "lumenreel", 40))
add("lumen", "One-sided cold thread", "E", shape="cold_one_sided", narrative="")
add("lumen", "Thread with no real exchange", "E", shape="", narrative="")
add("lumen", "No history at all", "E", shape="", narrative="", last=None, wf=None)
add("lumen", "Newsletter sender", "E", shape="newsletter",
    narrative="Sends a monthly product newsletter to a mailing list.")
add("lumen", "Competitor (client keyword rule)", "E", title="Executive Producer",
    company=("video production studio for brands", "Copperline Films", "copperline", 60))
add("lumen", "Vendor (client keyword rule)", "E", title="Account Manager",
    company=("camera and lighting equipment rental", "Gaffer Supply Co", "gaffersupply", 30))
# ---- Tier E: Claude judges what the rules leave ---------------------------------------------
add("lumen", "Competitor (Claude verdict)", "E", title="Partner",
    company=("creative services firm", "Northwind Creative", "northwindcreative", 25),
    narrative="A rival studio founder; friendly peer, same offer to the same brands.")
add("lumen", "Vendor (Claude verdict)", "E", title="Owner",
    company=("post-production services", "Cutroom Edit", "cutroom", 15),
    narrative="Supplies the client with edit suites; invoices the client monthly.")
# ---- Tier E: first-email vendor check (onboarding) ----------------------------------------
v = add("lumen", "Vendor by first email (cold pitch)", "E", title="Freelance Producer",
        company=("production freelancer", "Kestrel Freelance", "kestrel", 1))
emails[v["id"]] = {"sender": v["work_email"], "to": "ops@lumenreel.example.com",
                   "subject": "Available for your next shoot",
                   "body": "Sharing our rates and availability, available for hire."}
v = add("lumen", "First email asked the client for a quote", "B",
        title="Brand Director", 
        narrative="Commissions the client for seasonal campaigns; asked for a quote first.")
emails[v["id"]] = {"sender": v["work_email"], "to": "ops@lumenreel.example.com",
                   "subject": "Quote for spring campaign", "body": "Could you send a quote?"}
v = add("lumen", "First email was with a different person", "C", title="Studio Manager",
        company=("photo studio", "Lantern Studio", "lanternstudio", 8))
emails[v["id"]] = {"sender": "someone.else@lanternstudio.example.com",
                   "to": "ops@lumenreel.example.com", "subject": "Booking",
                   "body": "Booking you for the March shoot, purchase order attached."}
# ---- Guards that keep real relationships out of E -----------------------------------------
add("lumen", "Latest email one-sided, real past work", "B", title="Brand Manager",
    shape="cold_one_sided",
    narrative="Previously collaborated on a launch film; the latest email went unanswered.")
add("lumen", "Already suggested (never auto-E)", "C", title="Office Manager",
    shape="cold_one_sided", narrative="", last_suggested=days_ago(20),
    dnc_reason="cold_outreach")
add("lumen", "Cold shape but billed (never cold)", "B", title="Brand Lead", shape="cold_one_sided",
    narrative="", has_billing=True, last=500, company=SHARED)
add("lumen", "Silent copy on a project thread", "C", title="Coordinator", shape="project_cc",
    narrative="", projects=[{"name": "Holiday film", "notes": "sat in on the pitch calls"}])
add("lumen", "Replied at least once (never cold)", "C", title="Sales Lead", shape="",
    narrative="", inbound_reply_count=2)

# ---- Tier D ---------------------------------------------------------------------------------
add("lumen", "Active client, no deliverable email", "D", title="Head of Brand", has_billing=True,
    last=30, narrative="Current project in production.", wf={"status": "not_found"},
    work_email="old.inbox@retired-domain.example.com")
add("lumen", "Address at a former employer, none found", "D", title="Creative Director",
    wf={"status": "not_found", "stale_address": True})
b = add("lumen", "Own-domain address, BounceBan good", "B",
        title="Marketing Manager", wf={"status": "not_found"})
bounceban[b["work_email"]] = "good"
b = add("lumen", "Own-domain address, BounceBan bad", "D",
        title="Content Lead", wf={"status": "not_found"})
bounceban[b["work_email"]] = "bad"
add("lumen", "Own-domain address, BounceBan risky", "B",
    title="Brand Strategist", wf={"status": "not_found"})
add("lumen", "Waterfall outage (nothing written)", "B", title="Brand Director", 
    wf={"status": "outage"}, email_status="")
add("lumen", "Do-not-contact, no email (E beats D)", "E", do_not_contact=True,
    dnc_reason="client_dnc", wf={"status": "not_found"},
    work_email="gone@closed-company.example.com")
r = add("lumen", "Client's outreach bounced after onboarding", "D", title="VP Marketing")
events["bounced"].append(r["id"])
r = add("lumen", "Recovered from D with a new address", "B", title="Marketing Lead",
        wf={"status": "not_found"}, work_email="first.last@old-job.example.com")
events["recovered"][r["id"]] = "new.address@" + r["company_domain"]

# ---- A, B, C for what is left ---------------------------------------------------------------
add("lumen", "Active client", "A", title="VP Brand Marketing", has_billing=True, last=40,
    narrative="Current project in production; invoicing this month.", important=True)
add("lumen", "Re-contacted lapsed client (win-back)", "B", title="Marketing Director",
    has_billing=True, last=60, narrative="Paid work ended last year; checking in to win back.")
add("lumen", "Past client silent more than 183 days", "B", title="Creative Lead",
    revenue_total=18000.0, last=400)
add("lumen", "Prospect: ideal-client fit, no evidence", "B", title="Brand Manager")
add("lumen", "Only a quoted project (pre-sale)", "B", title="Marketing Manager",
    projects=[{"name": "Spring launch", "notes": "estimate sent, proposal stage"}])
add("lumen", "Delivered project, recent", "A", title="Head of Content", last=20,
    projects=[{"name": "Launch film", "notes": "shoot wrapped, final cut delivered"}],
    narrative="Current project in production.")
add("lumen", "Close that never happened", "B", title="Brand Director",
    projects=[{"name": "Retainer", "notes": "pitch went well but no contract signed"}])
add("lumen", "Moved company: old billing does not count", "B", title="Marketing Director",
    has_billing=True, last_touch_company="Stonebridge Skincare", last=30)
add("lumen", "Moved to a non-fit company: connector", "C", title="Operations Analyst",
    company=("logistics software", "Routewise", "routewise", 300), has_billing=True,
    last_touch_company="Stonebridge Skincare")
add("lumen", "Not a marketing role: connector", "C", title="Finance Manager")
add("lumen", "Anti-ICP agency, even though billed", "C", title="Creative Director",
    company=("advertising agency", "Redline Advertising Agency", "redline", 200), has_billing=True)
add("lumen", "Colleague at a company that paid the client", "A", title="Brand Manager",
    company=SHARED, last=50, narrative="Current project in production.")
add("lumen", "Operator pinned 'prospect'", "B", title="CMO", has_billing=True, last=15,
    narrative="Current project in production.", relationship_lock="prospect")
add("lumen", "Pinned 'client', moved, no evidence", "C", title="Analyst",
    company=("data consultancy", "Ledgerline", "ledgerline", 50), relationship_lock="client",
    last_touch_company="Stonebridge Skincare")
add("lumen", "Operator pinned 'not ICP'", "C", title="Marketing Director", icp_locked=False)
add("lumen", "Outside the client's size band", "C", title="Marketing Director",
    company=("consumer candle brand", "Wickhaven", "wickhaven", 12))
add("lumen", "Strong title but not a consumer brand", "C", title="Marketing Director",
    company=("industrial pumps manufacturer", "Steelvale Pumps", "steelvale", 900))

# ---- Second archetype: agency-side, past clients stay A ----------------------------------
NG = "northgate"
add(NG, "Past client silent 900 days, kept in A", "A", title="Executive Producer",
    company=agency(), has_billing=True, last=900, narrative="Long history of jobs together.")
add(NG, "Agency producer, no evidence yet", "B", title="Senior Producer", company=agency())
add(NG, "Competitor production company", "E", title="Executive Producer",
    company=("commercial production company", "Tallgrass Pictures", "tallgrass", 40))
add(NG, "Vendor: camera rental", "E", title="Rental Agent",
    company=("camera rental house", "Lensworks", "lensworks", 20))
add(NG, "Current coworker", "E", title="Line Producer",
    company=("production company", "Northgate Productions", "northgate", 30))
add(NG, "Brand marketer: not this client's buyer", "C", title="Marketing Director")
add(NG, "Active agency client", "A", title="Creative Director", company=agency(), has_billing=True,
    last=25, narrative="Invoicing this month on two spots.")
add(NG, "Agency client with no deliverable email", "D", title="Head of Production",
    company=agency(), wf={"status": "not_found"}, work_email="hp@retired-shop.example.com")

# ---- Generic fallback: words from the client's written profile ---------------------------
FN = "fieldnote"
add(FN, "Generic: role and company match", "B", title="Founder",
    company=("fintech startup for payroll", "Paywell", "paywell", 30))
add(FN, "Generic: company matches only", "B", title="Office Coordinator",
    company=("software startup", "Gridleaf", "gridleaf", 60))
add(FN, "Generic: neither matches", "C", title="Barista",
    company=("coffee shop", "Corner Roast", "cornerroast", 6))
add(FN, "Generic: past client silent 300 days", "B", title="Product Lead",
    company=("software startup", "Brightloom", "brightloom", 90), has_billing=True, last=300)

# Fix-ups that need another contact's address.
for c in contacts:
    if c["scenario"] == "Current coworker at the client":
        c["work_email"] = "producer@lumenreel.example.com"
    if c["scenario"] == "Current coworker":
        c["work_email"] = "lp@northgate.example.com"
    if c["scenario"] == "Moved company: old billing does not count":
        c["previous_work_email"] = "md@stonebridge.example.com"


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    files = {"clients.json": CLIENTS, "contacts.json": contacts, "first_emails.json": emails,
             "bounceban.json": bounceban, "waterfall.json": waterfall, "events.json": events,
             "meta.json": {"today": TODAY.isoformat()}}
    for name, data in files.items():
        (OUT / name).write_text(json.dumps(data, indent=2) + "\n")
    print(f"wrote {len(contacts)} contacts for {len(CLIENTS)} fictional clients to {OUT}")


if __name__ == "__main__":
    main()
