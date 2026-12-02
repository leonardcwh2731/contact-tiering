from __future__ import annotations

from conftest import ROOT, ago, make

from contact_tiering import ranking
from contact_tiering.fixtures import load_sample
from contact_tiering.sample_run import run_sample


def test_rank_is_gapless_a_then_b_then_c_and_d_e_unranked():
    roster = [make(id="c1", tier="C"), make(id="b1", tier="B"), make(id="d1", tier="D", rank=4),
              make(id="a1", tier="A"), make(id="e1", tier="E", rank=9), make(id="b2", tier="B")]
    assert ranking.compress(roster) == 4
    by = {c.id: c.rank for c in roster}
    assert by["a1"] == 1 and by["c1"] == 4 and by["d1"] is None and by["e1"] is None
    assert ranking.is_gapless(roster)


def test_within_tier_order_important_quality_recency_id():
    roster = [make(id="z", tier="B", relationship_quality=90),
              make(id="y", tier="B", important=True, relationship_quality=10),
              make(id="x", tier="B", relationship_quality=None),
              make(id="w", tier="B", relationship_quality=90, last_interaction=ago(5))]
    ranking.compress(roster)
    assert [c.id for c in sorted(roster, key=lambda c: c.rank)] == ["y", "w", "z", "x"]


def test_demotion_then_compress_closes_the_gap():
    roster = [make(id=f"c{i}", tier="B", relationship_quality=float(100 - i)) for i in range(5)]
    ranking.compress(roster)
    roster[2].tier = "D"
    ranking.compress(roster)
    assert ranking.is_gapless(roster) and roster[2].rank is None


def test_splice_inserts_and_shifts_tail():
    roster = [make(id=f"c{i}", tier="B", relationship_quality=float(90 - 10 * i))
              for i in range(3)]
    ranking.compress(roster)
    new = make(id="n", tier="B", relationship_quality=85.0)
    roster.append(new)
    assert ranking.splice(roster, new) == 2
    assert ranking.is_gapless(roster)


def test_every_sample_contact_lands_in_its_expected_tier():
    sample = load_sample(ROOT / "data" / "sample")
    result = run_sample(sample)
    wrong = [(c.id, c.tier, sample.expected[c.id]) for roster in result.values()
             for c in roster if c.tier != sample.expected[c.id]]
    assert wrong == []
    assert all(ranking.is_gapless(r) for r in result.values())
    assert len(sample.contacts) >= 55
