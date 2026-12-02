"""Supabase (PostgREST) store: loads one client's contacts and writes tiers back.

The demo and tests use plain lists; this adapter shows the production shape.
"""

from __future__ import annotations

import json
import os
import urllib.request
from typing import List

from ..models import Contact

TABLE = "contacts"


def _headers(extra: dict | None = None) -> dict:
    key = os.environ["SUPABASE_SERVICE_ROLE_KEY"]
    return {"apikey": key, "Authorization": f"Bearer {key}",
            "Content-Type": "application/json", **(extra or {})}


class SupabaseTierStore:
    """Paged reads (to get past the 1,000-row default) and per-contact tier writes."""

    def __init__(self, page: int = 1000) -> None:
        self.base = os.environ["SUPABASE_URL"].rstrip("/") + "/rest/v1/" + TABLE
        self.page = page

    def load_rows(self, client_id: str) -> List[dict]:
        """Every row for one client, page by page."""
        rows: List[dict] = []
        start = 0
        while True:
            req = urllib.request.Request(
                f"{self.base}?client_id=eq.{client_id}&select=*",
                headers=_headers({"Range": f"{start}-{start + self.page - 1}"}))
            with urllib.request.urlopen(req, timeout=60) as resp:  # noqa: S310
                batch = json.loads(resp.read())
            rows += batch
            if len(batch) < self.page:
                return rows
            start += self.page

    def save_tier(self, contact: Contact) -> None:
        """Write the tier, reason, saved tier and rank for one contact."""
        body = json.dumps({"tier": contact.tier, "tier_reason": contact.tier_reason,
                           "intended_tier": contact.intended_tier, "rank": contact.rank,
                           "do_not_contact": contact.do_not_contact,
                           "dnc_reason": contact.dnc_reason or None}).encode()
        req = urllib.request.Request(f"{self.base}?id=eq.{contact.id}", data=body,
                                     method="PATCH", headers=_headers())
        urllib.request.urlopen(req, timeout=30).close()  # noqa: S310
