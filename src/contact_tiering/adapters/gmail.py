"""Gmail adapter: reads the first message with a contact (read-only scope, nothing stored)."""

from __future__ import annotations

import base64
import json
import os
import urllib.parse
import urllib.request
from typing import Optional

from ..models import ClientProfile, Contact
from ..ports import FirstEmail

BASE = "https://gmail.googleapis.com/gmail/v1/users/me/messages"


def _get(url: str) -> dict:
    req = urllib.request.Request(url, headers={
        "Authorization": f"Bearer {os.environ['GMAIL_ACCESS_TOKEN']}"})
    with urllib.request.urlopen(req, timeout=30) as resp:  # noqa: S310 - fixed https URL
        return json.loads(resp.read())


class GmailFirstEmailReader:
    """Lists every message to or from the contact's known addresses and opens the oldest."""

    def first_email(self, client: ClientProfile, contact: Contact) -> Optional[FirstEmail]:
        """The earliest non-draft message, or None."""
        addrs = [a for a in (contact.work_email, contact.previous_work_email) if a]
        if not addrs:
            return None
        q = "(" + " OR ".join(f"from:{a} OR to:{a}" for a in addrs) + ") -in:drafts"
        ids, token = [], ""
        while True:
            url = f"{BASE}?q={urllib.parse.quote(q)}&maxResults=500"
            data = _get(url + (f"&pageToken={token}" if token else ""))
            ids += [m["id"] for m in data.get("messages", [])]
            token = data.get("nextPageToken", "")
            if not token:
                break
        if not ids:
            return None
        msg = _get(f"{BASE}/{ids[-1]}?format=full")  # Gmail lists newest first
        headers = {h["name"].lower(): h["value"] for h in msg["payload"].get("headers", [])}
        raw = msg["payload"].get("body", {}).get("data", "")
        body = base64.urlsafe_b64decode(raw + "==").decode("utf-8", "ignore") if raw else ""
        return FirstEmail(sender=headers.get("from", ""), to=headers.get("to", ""),
                          subject=headers.get("subject", ""),
                          body=(body or msg.get("snippet", ""))[:1800],
                          date=headers.get("date", ""))
