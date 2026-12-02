from __future__ import annotations

from conftest import ROOT

from contact_tiering.adapters import bounceban, claude, gmail, supabase_store
from contact_tiering.adapters.mock import MockDeliverability, MockTierEClassifier
from contact_tiering.fixtures import load_sample
from contact_tiering.sample_run import mock_services


def test_demo_uses_mocks_only():
    svc = mock_services(load_sample(ROOT / "data" / "sample"))
    assert isinstance(svc.tier_e, MockTierEClassifier)
    assert isinstance(svc.deliverability, MockDeliverability)


def test_real_adapters_read_keys_from_env_only():
    for mod in (claude, gmail, bounceban, supabase_store):
        src = open(mod.__file__).read()
        assert "os.environ[" in src
        assert "sk-" not in src and "Bearer ey" not in src
