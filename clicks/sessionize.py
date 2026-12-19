"""Assign session ids: a new session starts after more than `gap` seconds of inactivity."""
from __future__ import annotations

from itertools import groupby


def sessionize(events: list[dict], gap: int = 1800) -> list[dict]:
    out = []
    for user, evs in groupby(sorted(events, key=lambda e: (e["user"], e["ts"])), key=lambda e: e["user"]):
        n, last = 0, None
        for e in evs:
            if last is not None and e["ts"] - last > gap:
                n += 1
            last = e["ts"]
            out.append({**e, "session_id": f"{user}-{n}"})
    return out
