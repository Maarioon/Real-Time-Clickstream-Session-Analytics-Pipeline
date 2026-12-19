from clicks.dedupe import dedupe
from clicks.funnel import funnel
from clicks.sessionize import sessionize


def ev(i, user, ts, typ="page_view"):
    return {"event_id": i, "user": user, "ts": ts, "type": typ}


def test_dedupe_out_of_order_duplicates():
    r = dedupe([ev("a", "u", 50), ev("a", "u", 10), ev("b", "u", 20)])
    assert [(e["event_id"], e["ts"]) for e in r] == [("a", 10), ("b", 20)]
    assert dedupe([ev("a", "u", 50), ev("a", "u", 10)], keep="latest")[0]["ts"] == 50


def test_session_gap_boundary():
    r = sessionize([ev("1", "u", 0), ev("2", "u", 1800), ev("3", "u", 3601)])
    assert [e["session_id"] for e in r] == ["u-0", "u-0", "u-1"]          # exactly 30 min stays in the session


def test_late_event_merges_sessions():
    base = [ev("1", "u", 0), ev("3", "u", 3000)]
    assert len({e["session_id"] for e in sessionize(base)}) == 2
    late = base + [ev("2", "u", 1500)]
    assert len({e["session_id"] for e in sessionize(late)}) == 1


def test_funnel_requires_order():
    evs = [ev("1", "a", 1, "page_view"), ev("2", "a", 2, "add_to_cart"), ev("3", "a", 3, "purchase"),
           ev("4", "b", 1, "add_to_cart"), ev("5", "b", 2, "purchase"),            # never viewed first
           ev("6", "c", 1, "page_view"), ev("7", "c", 2, "add_to_cart")]
    assert funnel(evs) == {"page_view": 2, "add_to_cart": 2, "purchase": 1}
