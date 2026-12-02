"""Load the synthetic sample roster into the package's data types."""

from __future__ import annotations

import json
from dataclasses import dataclass, fields
from datetime import date
from pathlib import Path
from typing import Dict, List, Optional

from .models import ClientProfile, Contact, Project
from .tier_d import WaterfallOutcome

_CONTACT_FIELDS = {f.name for f in fields(Contact)}


@dataclass
class Sample:
    """Everything the demo needs, loaded from ``data/sample``."""

    today: date
    clients: Dict[str, ClientProfile]
    contacts: List[Contact]
    expected: Dict[str, str]
    scenario: Dict[str, str]
    client_of: Dict[str, str]
    first_emails: Dict[str, dict]
    bounceban: Dict[str, str]
    waterfall: Dict[str, WaterfallOutcome]
    bounced: List[str]
    recovered: Dict[str, str]


def _date(value: Optional[str]) -> Optional[date]:
    return date.fromisoformat(value) if value else None


def contact_from_row(row: dict) -> Contact:
    """Build a Contact from one fixture row, ignoring the demo-only keys."""
    data = {k: v for k, v in row.items() if k in _CONTACT_FIELDS}
    data["last_interaction"] = _date(row.get("last_interaction"))
    data["last_suggested"] = _date(row.get("last_suggested"))
    data["projects"] = [Project(**p) for p in row.get("projects", [])]
    data.setdefault("email_status", "")
    return Contact(**data)


def load_sample(root: Path) -> Sample:
    """Read every fixture file under ``root``."""

    def read(name: str):
        return json.loads((root / name).read_text())

    rows = read("contacts.json")
    events = read("events.json")
    return Sample(
        today=date.fromisoformat(read("meta.json")["today"]),
        clients={c["client_id"]: ClientProfile(**c) for c in read("clients.json")},
        contacts=[contact_from_row(r) for r in rows],
        expected={r["id"]: r["expected_tier"] for r in rows},
        scenario={r["id"]: r["scenario"] for r in rows},
        client_of={r["id"]: r["client_id"] for r in rows},
        first_emails=read("first_emails.json"),
        bounceban=read("bounceban.json"),
        waterfall={k: WaterfallOutcome(**v) for k, v in read("waterfall.json").items()},
        bounced=events["bounced"],
        recovered=events["recovered"],
    )
