# Real-Time Clickstream & Session Analytics Pipeline

Dedupe out-of-order click events, sessionize on a 30-minute inactivity gap and compute funnel conversion, with late-arriving events handled cleanly.

![Architecture](docs/architecture.svg)

## Problem

E-commerce and SaaS products depend on high-volume event streams (page_view, add_to_cart, checkout_started, purchase) to measure funnel drop-off, session length and conversion in near real time.

## Architecture

- Producers (or a simulator) write to Kinesis/MSK; Firehose lands raw JSON in S3 (bronze).
- Glue Spark jobs deduplicate on `event_id`, assign `session_id` by inactivity gap and write partitioned Iceberg/Parquet tables (silver/gold).
- Athena or Redshift serves funnel and session queries. The same logic is implemented here in pure Python so it is testable without a cluster; `sql/` holds the Athena equivalents.

| Component | Role |
|---|---|
| `clicks/dedupe.py` | Keeps the earliest/latest copy per event_id; tolerant of out-of-order arrival |
| `clicks/sessionize.py` | Gap-based session assignment per user |
| `clicks/funnel.py` | viewed -> carted -> purchased conversion with ordered-step semantics |
| `sql/` | Athena sessionization and funnel queries |

## Operational challenges and how this design handles them

| Challenge | Approach |
|---|---|
| Out-of-order and duplicate events | Sort by event time, dedupe on id before sessionizing |
| Late events | Sessions are recomputed per user partition so a late event can merge two sessions |
| Funnel correctness | A user counts for a step only if earlier steps happened first |

## Getting started

```bash
pip install -r requirements-dev.txt && python -m pytest
```

## How to prove it works

- `pytest` covers duplicates, session boundary at exactly 30 minutes, late events merging sessions, funnel ordering.

## Layout

```
src dirs   clicks
other       sql
tests/      unit tests
```

## License

MIT
