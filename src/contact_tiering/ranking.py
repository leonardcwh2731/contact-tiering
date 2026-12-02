"""One gapless rank across A, then B, then C. D and E carry no rank.

Within a tier the order is: contacts the operator marked important first, then the relationship
quality score (written by an earlier step), then the most recent interaction, then the id
so ties always break the same way. In production this is one atomic Postgres function, run
after every demotion so the survivors renumber 1..N with no gaps.
"""

from __future__ import annotations

from typing import List, Optional, Tuple

from .models import REACHABLE_TIERS, Contact

_TIER_ORDER = {"A": 1, "B": 2, "C": 3}


def _sort_key(c: Contact) -> Tuple[int, int, float, int, str]:
    quality = c.relationship_quality
    recency = c.last_interaction.toordinal() if c.last_interaction else 0
    return (
        _TIER_ORDER[c.tier or "C"],
        0 if c.important else 1,
        -(quality if quality is not None else -1.0),
        -recency,
        c.id,
    )


def compress(contacts: List[Contact]) -> int:
    """Rank every A/B/C contact 1..N and clear the rank on everyone else. Returns N."""
    ranked = sorted((c for c in contacts if c.tier in REACHABLE_TIERS), key=_sort_key)
    for c in contacts:
        if c.tier not in REACHABLE_TIERS:
            c.rank = None
    for i, c in enumerate(ranked, 1):
        c.rank = i
    return len(ranked)


def splice(contacts: List[Contact], new: Contact) -> Optional[int]:
    """Insert one new contact at its slot and shift the tail down by one. Returns the slot."""
    if new.tier not in REACHABLE_TIERS:
        new.rank = None
        return None
    key = _sort_key(new)
    slot = 1 + sum(1 for c in contacts
                   if c.id != new.id and c.tier in REACHABLE_TIERS and _sort_key(c) < key)
    for c in contacts:
        if c.id != new.id and c.rank is not None and c.rank >= slot:
            c.rank += 1
    new.rank = slot
    return slot


def is_gapless(contacts: List[Contact]) -> bool:
    """True when the A/B/C ranks are exactly 1..N and D/E carry none."""
    ranks = sorted(c.rank for c in contacts if c.tier in REACHABLE_TIERS and c.rank is not None)
    unranked_ok = all(c.rank is None for c in contacts if c.tier not in REACHABLE_TIERS)
    return unranked_ok and ranks == list(range(1, len(ranks) + 1))
