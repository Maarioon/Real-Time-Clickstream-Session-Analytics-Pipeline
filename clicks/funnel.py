"""Funnel conversion: a user reaches a step only after reaching the previous one, in order."""
from __future__ import annotations

STEPS = ["page_view", "add_to_cart", "purchase"]


def funnel(events: list[dict], steps: list[str] = STEPS) -> dict[str, int]:
    by_user: dict[str, list[dict]] = {}
    for e in sorted(events, key=lambda e: e["ts"]):
        by_user.setdefault(e["user"], []).append(e)
    counts = {s: 0 for s in steps}
    for evs in by_user.values():
        i = 0
        for e in evs:
            if i < len(steps) and e["type"] == steps[i]:
                counts[steps[i]] += 1
                i += 1
    return counts
