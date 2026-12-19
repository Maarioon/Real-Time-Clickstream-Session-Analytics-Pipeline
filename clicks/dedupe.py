"""Deduplicate events by event_id."""
from __future__ import annotations


def dedupe(events: list[dict], keep: str = "earliest") -> list[dict]:
    pick = min if keep == "earliest" else max
    best: dict[str, dict] = {}
    for e in events:
        cur = best.get(e["event_id"])
        best[e["event_id"]] = e if cur is None else pick(cur, e, key=lambda x: x["ts"])
    return sorted(best.values(), key=lambda e: (e["user"], e["ts"]))
