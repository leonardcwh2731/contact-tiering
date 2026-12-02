"""BounceBan deliverability check, called through the Monid gateway.

Used for one Tier D question: when no new address is found, does the address we already hold
(on the person's own company domain) still deliver? good keeps it, bad sends the contact to D,
risky or an outage keeps the stored address.
"""

from __future__ import annotations

import json
import os
import time
import urllib.request

BASE = "https://api.monid.ai"


def _request(method: str, path: str, body: dict | None = None) -> dict:
    req = urllib.request.Request(BASE + path, method=method,
                                 data=json.dumps(body).encode() if body else None, headers={
                                     "Authorization": f"Bearer {os.environ['MONID_API_KEY']}",
                                     "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=60) as resp:  # noqa: S310 - fixed https URL
        return json.loads(resp.read())


class BounceBanDeliverability:
    """Runs the BounceBan email-verify endpoint and waits for the result."""

    def verify(self, email: str) -> str:
        """good | risky | bad | outage."""
        try:
            run = _request("POST", "/v1/run", {"provider": "anyapi", "endpoint": "/email.verify",
                                               "input": {"body": {"email": email,
                                                                  "route": "bounceban"}}})
            deadline = time.time() + 90
            while run.get("status") not in ("COMPLETED", "FAILED", "CANCELLED"):
                if time.time() > deadline:
                    return "outage"
                time.sleep(2)
                run = _request("GET", f"/v1/runs/{run['runId']}")
        except Exception:  # noqa: BLE001 - an outage is never a verdict
            return "outage"
        if run.get("status") != "COMPLETED":
            return "outage"
        data = (run.get("output") or {}).get("data") or {}
        items = data.get("items") if isinstance(data.get("items"), list) else [data]
        status = str((items[0] if items else {}).get("status") or "").lower()
        return status if status in ("good", "risky", "bad") else "outage"
