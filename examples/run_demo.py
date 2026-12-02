"""Tier a synthetic roster of three fictional clients and print each contact's tier and reason.

No keys, no network: Claude, Gmail and BounceBan are replaced by rule-based mocks.
Run ``python scripts/make_sample_data.py`` first if ``data/sample`` is empty.
"""

from __future__ import annotations

import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from contact_tiering.fixtures import load_sample  # noqa: E402
from contact_tiering.ranking import is_gapless  # noqa: E402
from contact_tiering.sample_run import run_sample  # noqa: E402

ORDER = {"A": 0, "B": 1, "C": 2, "D": 3, "E": 4}


def _cut(text: str, width: int) -> str:
    return text if len(text) <= width else text[: width - 3] + "..."


def main() -> None:
    sample = load_sample(ROOT / "data" / "sample")
    result = run_sample(sample)
    matched = 0
    for client_id, roster in result.items():
        profile = sample.clients[client_id]
        counts = Counter(c.tier for c in roster)
        print("=" * 100)
        print(f"{profile.company_name}  ·  strategy '{profile.strategy}'")
        print("  Tiers: " + "  ".join(f"{t}={counts.get(t, 0)}" for t in "ABCDE")
              + f"   ·   gapless rank: {'yes' if is_gapless(roster) else 'NO'}")
        print(f"  {'rank':>4}  tier  {'scenario':<46} reason")
        for c in sorted(roster, key=lambda x: (ORDER[x.tier], x.rank or 0, x.id)):
            ok = c.tier == sample.expected[c.id]
            matched += ok
            rank = str(c.rank) if c.rank else "-"
            saved = f" [saved tier {c.intended_tier}]" if c.intended_tier else ""
            flag = "" if ok else f"   <-- expected {sample.expected[c.id]}"
            print(f"  {rank:>4}   {c.tier}    {_cut(sample.scenario[c.id], 46):<46} "
                  f"{_cut(c.tier_reason, 66)}{saved}{flag}")
    total = len(sample.contacts)
    print("=" * 100)
    print(f"{matched}/{total} contacts landed in the tier the production rules give them.")


if __name__ == "__main__":
    main()
