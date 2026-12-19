# Real-Time Clickstream & Session Analytics Pipeline

> **New here? Start with the [step-by-step guide](docs/STEP-BY-STEP.md)** and the **[hands-on walkthrough](docs/WALKTHROUGH.md).** The guide walks through prerequisites, setup, building each component, deploying, verifying, troubleshooting and adapting the project to your own.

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

Full detail, with Windows and macOS/Linux commands, expected output and troubleshooting, is in the [step-by-step guide](docs/STEP-BY-STEP.md). The short version:

1. Install Git and Python 3.11+ (add Docker Desktop and Terraform if the guide's prerequisites list them).
2. Clone and enter the repo: `git clone https://github.com/Maarioon/Real-Time-Clickstream-Session-Analytics-Pipeline.git` then `cd` into it.
3. Create and activate a virtual environment: `python -m venv .venv` then `.\.venv\Scripts\Activate.ps1` (Windows) or `source .venv/bin/activate` (macOS/Linux).
4. Install and test:

```bash
pip install -r requirements-dev.txt && python -m pytest
```

5. Continue with *Build and understand it, step by step* in the guide to run the stack, deploy and adapt it.

## How to prove it works

- `pytest` covers duplicates, session boundary at exactly 30 minutes, late events merging sessions, funnel ordering.

## Layout

Every tracked file and what it is for (the step-by-step guide explains each one in depth):

| Path | What it is |
|---|---|
| `.github/workflows/ci.yml` | GitHub Actions pipeline (lint, test, validate on every push and pull request) |
| `README.md` | Project overview |
| `clicks/dedupe.py` | Deduplicate events by event_id. |
| `clicks/funnel.py` | Funnel conversion: a user reaches a step only after reaching the previous one, in order. |
| `clicks/sessionize.py` | Assign session ids: a new session starts after more than `gap` seconds of inactivity. |
| `conftest.py` | pytest configuration so tests can import the project from the repo root |
| `docs/architecture.md` | Documentation |
| `requirements-dev.txt` | Python dependencies |
| `sql/funnel.sql` | SQL script |
| `sql/sessionize.sql` | SQL script |
| `tests/test_core.py` | Unit tests (4 test functions) |

## License

MIT
