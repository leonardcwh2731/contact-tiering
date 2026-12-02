"""Claude adapters (Anthropic Messages API). Optional: used only when ANTHROPIC_API_KEY is set.

Claude Haiku judges Tier E leftovers and the re-contacted-client question; Claude Sonnet reads
the first email for the vendor check. The prompts are short examples, not production prompts.
"""

from __future__ import annotations

import json
import os
import urllib.request
from typing import Dict, List, Optional

from ..models import ClientProfile, Contact
from ..ports import FirstEmail, TierEVerdict, VendorCall

API_URL = "https://api.anthropic.com/v1/messages"
HAIKU = "claude-haiku-4-5-20251001"
SONNET = "claude-sonnet-4-6"

# example prompt, simplified
TIER_E_PROMPT = (
    "Decide if each contact should never be contacted for this client. Reasons: newsletter "
    "(one-way broadcast), cold_outreach (one-sided, never a real reply), vendor (the client pays "
    "them), competitor (sells what the client sells). A past client, a real prospect or anyone "
    "on a delivered project is 'none'. Return a JSON array of {\"id\", \"reason\", \"why\"}."
)
# example prompt, simplified
ACTIVE_PROMPT = (
    "This contact was a paying client and was emailed again recently. Is there live paid work "
    "now (client), or is the client following up to win them back (prospect)? If unsure, "
    "answer prospect. Return JSON {\"verdict\": \"client\"|\"prospect\"}."
)
# example prompt, simplified
VENDOR_PROMPT = (
    "From the first email between the client's team and this contact, is the contact a vendor "
    "(they pitched the client for work, or the client booked or briefed them)? Also say whether "
    "the email is with the same person as the card. Return JSON {\"verdict\": "
    "\"vendor\"|\"not_vendor\"|\"unclear\", \"same_person\": \"yes\"|\"no\"|\"unclear\", "
    "\"reason\": \"<15 words, no quotes\"}."
)
# example prompt, simplified
WHO_PAYS_PROMPT = (
    "Who pays whom? Return JSON {\"direction\": \"client_pays_contact\"|"
    "\"contact_pays_client\"|\"neither\"}."
)


def _call(model: str, system: str, user: str, max_tokens: int = 800) -> str:
    key = os.environ["ANTHROPIC_API_KEY"]
    body = json.dumps({"model": model, "max_tokens": max_tokens, "temperature": 0,
                       "system": system, "messages": [{"role": "user", "content": user}]})
    req = urllib.request.Request(API_URL, data=body.encode(), method="POST", headers={
        "x-api-key": key, "anthropic-version": "2023-06-01", "content-type": "application/json"})
    with urllib.request.urlopen(req, timeout=60) as resp:  # noqa: S310 - fixed https URL
        data = json.loads(resp.read())
    return "".join(b.get("text", "") for b in data.get("content", []))


def _json(text: str):
    start = min([i for i in (text.find("["), text.find("{")) if i >= 0] or [0])
    return json.loads(text[start:])


def _card(c: Contact) -> dict:
    return {"id": c.id, "title": c.job_title, "company": c.company_name,
            "shape": c.engagement_shape, "narrative": c.narrative[:900]}


class ClaudeTierEClassifier:
    """Claude Haiku over the contacts the rules could not settle."""

    def classify(self, profile: ClientProfile, contacts: List[Contact]) -> Dict[str, TierEVerdict]:
        """Return positive verdicts only."""
        user = json.dumps({"client_sells": profile.sells, "contacts": [_card(c) for c in contacts]})
        out: Dict[str, TierEVerdict] = {}
        for item in _json(_call(HAIKU, TIER_E_PROMPT, user, 2000)):
            reason = str(item.get("reason") or "").lower()
            if reason in ("newsletter", "cold_outreach", "vendor", "competitor"):
                out[str(item.get("id"))] = TierEVerdict(reason, str(item.get("why") or ""))
        return out


class ClaudeActiveClientJudge:
    """Claude Haiku: active paid work now, or a lapsed client being followed up?"""

    def still_active(self, contact: Contact) -> Optional[bool]:
        """Only an explicit 'client' keeps them active."""
        verdict = _json(_call(HAIKU, ACTIVE_PROMPT, json.dumps(_card(contact)), 60))
        return verdict.get("verdict") == "client"


class ClaudeVendorJudge:
    """Claude Sonnet, two passes: the first email, then who pays whom."""

    def judge(self, client: ClientProfile, contact: Contact, email: FirstEmail) -> VendorCall:
        """First pass over the first email."""
        user = json.dumps({"client": client.company_name, "contact": _card(contact),
                           "first_email": email.__dict__})
        v = _json(_call(SONNET, VENDOR_PROMPT, user, 300))
        return VendorCall(str(v.get("verdict")), str(v.get("same_person")), str(v.get("reason")))

    def who_pays(self, client: ClientProfile, contact: Contact, reason: str) -> str:
        """Second pass. Anything but 'client_pays_contact' clears the vendor verdict."""
        user = json.dumps({"client": client.company_name, "reason": reason, **_card(contact)})
        return str(_json(_call(SONNET, WHO_PAYS_PROMPT, user, 100)).get("direction"))
