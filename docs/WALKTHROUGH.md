# Hands-on walkthrough: from raw click events to sessions and a conversion funnel

Website click data arrives messy: the same event is delivered twice, events arrive out of order, and a "visit" is not a field anyone sends you. This project builds the three transformations every clickstream pipeline needs: **deduplicate**, **sessionize** (group clicks into visits by an inactivity gap) and **funnel** (how many users went view, then add to cart, then purchase, *in that order*). Each is a small Python function with tests, and a SQL twin you can run in Amazon Athena (or any engine with window functions).

Time: about 60 minutes. Python 3.11+ only; the SQL files are for you to run in Athena if you have the data in S3.

---

## The data

Every event is a dictionary:

```python
{"event_id": "a", "user": "u", "ts": 50, "type": "page_view"}   # ts is seconds
```

Pipeline order: **raw events -> dedupe -> sessionize -> funnel/aggregates**. In the SQL files these are the tables `silver.clicks_dedup` and `silver.clicks_sessionized`.

---

## Step 1. Tests

```powershell
git clone https://github.com/Maarioon/Real-Time-Clickstream-Session-Analytics-Pipeline.git
cd Real-Time-Clickstream-Session-Analytics-Pipeline
python -m venv .venv; .\.venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt
pytest -q
```

## Step 2. Deduplicate (`clicks/dedupe.py`)

Browsers retry, SDKs resend, queues redeliver: the same `event_id` can show up several times, sometimes with different timestamps. `dedupe(events, keep="earliest")` keeps **one** record per `event_id` (the earliest by default, or `keep="latest"`), and returns the result sorted by `(user, ts)`. Real run:

```python
dedupe([ev("a","u",50), ev("a","u",10), ev("b","u",20)])
# [('a', 10), ('b', 20)]          the duplicate of "a" arrived out of order; the earlier one wins
dedupe([ev("a","u",50), ev("a","u",10)], keep="latest")[0]["ts"]
# 50
```

Do this **before** sessionizing, otherwise duplicates inflate every count.

## Step 3. Sessionize (`clicks/sessionize.py`)

A session is a run of activity with no gap longer than `gap` seconds (default 1800, 30 minutes). `sessionize` sorts each user's events by time and assigns IDs `user-0`, `user-1`, and so on, starting a new session when the gap since the previous event is **strictly greater** than the limit. Real run:

```python
sessionize([ev("1","u",0), ev("2","u",1800), ev("3","u",3601)])
# session ids: ['u-0', 'u-0', 'u-1']
```

The event at exactly 1800 s stays in the session (the boundary is "more than 30 minutes"); the one at 3601 s (1801 s after the previous) starts a new session. This is the usual convention, and the test pins it down so your numbers match your SQL.

**Late data changes history.** An event that arrives late can *bridge* two sessions into one:

```text
events at t=0 and t=3000          -> 2 sessions (gap 3000 s)
add a late event at t=1500        -> 1 session  (gaps of 1500 s each)
```

That is why sessions must be recomputed for any user who received late events (re-run the user's partition), instead of being appended once and trusted forever.

## Step 4. The conversion funnel (`clicks/funnel.py`)

`funnel(events, steps=["page_view","add_to_cart","purchase"])` counts, per step, the users who reached it **after reaching the previous step, in time order**. A purchase with no earlier cart does not count as a purchase conversion. Real run with four users:

| User | Events in time order | Reaches |
|---|---|---|
| a | view, cart, purchase | all three steps |
| b | view, cart | view, cart |
| c | purchase only | nothing (never viewed) |
| d | view (t=1), purchase (t=5), cart (t=9) | view, cart (the purchase came before the cart, so it does not count) |

```text
funnel -> {'page_view': 3, 'add_to_cart': 3, 'purchase': 1}
```

Compare that with the simpler SQL in `sql/funnel.sql`, which counts **distinct users who ever did each action regardless of order**. For the same data it would say 3 viewers, 3 carters and 3 purchasers (a, c, d), overstating conversion. Decide which definition your business wants and write it down; the Python version is the strict, ordered one.

## Step 5. The same logic in Athena (`sql/`)

`sql/sessionize.sql` does sessionization with a window function, which is the standard pattern:

1. `LAG(event_ts) OVER (PARTITION BY user_id ORDER BY event_ts)` gives each event's previous timestamp,
2. a flag marks a **new session** when there is no previous event or the gap exceeds 1800 seconds,
3. a running `SUM(flag)` per user numbers the sessions, producing IDs like `user-0`.

To try it, put deduplicated events in S3 as Parquet, register `silver.clicks_dedup` in the Glue catalog (`user_id`, `event_id`, `event_ts`, `type`), and run the query in Athena. Verify the output against `sessionize()` on a few users: the two must agree.

## Step 6. Scale it up

The pure Python functions hold everything in memory, fine for tests and small batches. For real volume: ingest with Kinesis or Kafka, land raw JSON in S3 (bronze), run dedupe and sessionize as Athena CTAS or a Spark job (silver), and aggregate funnels per day (gold). Partition by event date and use Parquet.

## Exercises

1. Make `gap` configurable per site and add a **maximum session length** (for example 4 hours) so a bot cannot hold one session forever.
2. Add a time limit to the funnel (purchase within 24 hours of the first view).
3. Write the ordered funnel in SQL with `MIN(CASE WHEN ...)` timestamps per step and compare to `funnel()`.
4. Add `bounce rate` (sessions with a single event).
5. Add a property test: `sessionize(dedupe(x))` never produces more sessions than events.

## Troubleshooting

| Symptom | Cause | Fix |
|---|---|---|
| Session counts differ between Python and SQL | Different gap boundary (`>` versus `>=`) | Use strictly greater than in both |
| Funnel steps inflated | Duplicates or unordered counting | Dedupe first; use the ordered funnel |
| Sessions keep changing | Late data bridges sessions | Recompute affected users' partitions |
