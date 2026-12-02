from __future__ import annotations

from datetime import date, timedelta
from pathlib import Path

import pytest

from contact_tiering.models import ClientProfile, Contact

TODAY = date(2026, 12, 1)
ROOT = Path(__file__).resolve().parent.parent


def ago(days: int) -> date:
    return TODAY - timedelta(days=days)


def make(**kw) -> Contact:
    """A reachable, ideal-client contact with a warm two-way history, unless overridden."""
    base = dict(id="x1", full_name="Test Person", job_title="Marketing Director",
                company_name="Ashgrove Apparel", company_domain="ashgrove.example.com",
                company_description="consumer apparel brand", staff_count=400,
                work_email="tp@ashgrove.example.com", last_touch_company="Ashgrove Apparel",
                last_interaction=ago(90), engagement_shape="two_way",
                narrative="Worked together on shoots.", email_status="verified", icp=True)
    base.update(kw)
    return Contact(**base)


@pytest.fixture
def profile() -> ClientProfile:
    return ClientProfile(client_id="lumen", client_email="ops@lumenreel.example.com",
                         company_name="Lumen Reel Studio", strategy="brand_side",
                         sells="branded video", ideal_company="consumer brands",
                         ideal_contact="marketing leaders", staff_min=100, staff_max=2000)
