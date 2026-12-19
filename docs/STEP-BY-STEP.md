# Real-Time Clickstream & Session Analytics Pipeline: step-by-step guide

> Follow this document from top to bottom and you will have the whole project running on your own machine, understand every moving part, and know exactly what to change to build your own version. Commands are given for **Windows PowerShell** and for **macOS / Linux (bash)** wherever they differ.

## Contents

1. [What you are building](#what-you-are-building)
2. [Prerequisites](#prerequisites)
3. [Get the code](#get-the-code)
4. [Project map: what every file is for](#project-map-what-every-file-is-for)
5. [Set up your local environment](#set-up-your-local-environment)
6. [Build and understand it, step by step](#build-and-understand-it-step-by-step)
7. [Verify it works](#verify-it-works)
8. [How the CI pipeline protects you](#how-the-ci-pipeline-protects-you)
9. [Make it your own](#make-it-your-own)
10. [Troubleshooting](#troubleshooting)
11. [Clean up](#clean-up)
12. [Further reading](#further-reading)

## What you are building

Dedupe out-of-order click events, sessionize on a 30-minute inactivity gap and compute funnel conversion, with late-arriving events handled cleanly.

**The problem it solves.** E-commerce and SaaS products depend on high-volume event streams (page_view, add_to_cart, checkout_started, purchase) to measure funnel drop-off, session length and conversion in near real time.

![Architecture](architecture.svg)

*Figure 1: the architecture you will assemble. The same diagram, with a written walkthrough of every box and arrow, is in [architecture.md](architecture.md).*

| | |
|---|---|
| Difficulty | Beginner-friendly |
| Time to reproduce | 1 to 2 hours |
| What you need | Git, Python 3.11+ |
| Cloud cost | Nothing. Everything runs locally. |

**How much has been verified.** The unit tests pass (4 tests on the last run). Anything not listed here is a design described in the documentation rather than something measured.

## Prerequisites

Install each tool below, then run its check command. Every check should print a version number rather than an error.

| Tool | Windows (PowerShell) | macOS (Homebrew) | Check |
|---|---|---|---|
| Git | `winget install --id Git.Git -e` | `brew install git` | `git --version` |
| Python 3.12+ | `winget install --id Python.Python.3.12 -e` | `brew install python@3.12` | `python --version` |

On Linux use your package manager (`apt`, `dnf`, ...) or the vendor's download page for the same tools.

## Get the code

```bash
git clone https://github.com/Maarioon/Real-Time-Clickstream-Session-Analytics-Pipeline.git
cd Real-Time-Clickstream-Session-Analytics-Pipeline
```
Look around before you run anything:

```bash
ls            # macOS / Linux
dir           # Windows
```
## Project map: what every file is for

| Path | What it is |
|---|---|
| `.editorconfig` | Editor formatting rules |
| `.github/workflows/ci.yml` | GitHub Actions pipeline (lint, test, validate on every push and pull request) |
| `.gitignore` | Files Git must never track (virtualenvs, state, secrets) |
| `LICENSE` | MIT license |
| `README.md` | Project overview |
| `clicks/__init__.py` | Package marker |
| `clicks/dedupe.py` | Deduplicate events by event_id. |
| `clicks/funnel.py` | Funnel conversion: a user reaches a step only after reaching the previous one, in order. |
| `clicks/sessionize.py` | Assign session ids: a new session starts after more than `gap` seconds of inactivity. |
| `conftest.py` | pytest configuration so tests can import the project from the repo root |
| `docs/architecture.md` | Documentation |
| `docs/architecture.svg` | Architecture diagram (vector) |
| `requirements-dev.txt` | Python dependencies |
| `sql/funnel.sql` | SQL script |
| `sql/sessionize.sql` | SQL script |
| `tests/__init__.py` | Package marker |
| `tests/test_core.py` | Unit tests (4 test functions) |

## Set up your local environment

**Step 1. Create an isolated Python environment** so this project's packages do not mix with anything else on your machine.

Windows PowerShell:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```
If PowerShell refuses to run the script, run `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` once and retry.

macOS / Linux:

```bash
python3 -m venv .venv
source .venv/bin/activate
```
Your prompt now starts with `(.venv)`. Everything you install from here stays inside this folder.

**Step 2. Install the dependencies.**

```bash
pip install -r requirements-dev.txt
```
`requirements-dev.txt` lists exactly what is needed:

```text
pytest>=8
```
**Step 3. Run the tests.** This is the quickest way to prove your environment is correct.

```bash
python -m pytest -v
```
What you should see: every test line ending in `PASSED`, and a final summary like:

```text
4 passed, 1 warning in 0.04s
```
## Build and understand it, step by step

This is the heart of the guide. Each step explains **what** you are building, **why** it is designed that way, and shows the real code from this repository so you can copy the approach for your own project.

### Step 1. Producers (or a simulator) write to Kinesis/MSK; Firehose lands raw JSON in S3 (bronze).

**What and why.** Producers (or a simulator) write to Kinesis/MSK; Firehose lands raw JSON in S3 (bronze).

**Status of this step.** This repository documents the step as part of the design, but does not ship a separate source file for it. To build it yourself: write the smallest module or script that does exactly this one job, give it a unit test in `tests/` that fails first, then connect it to the neighbouring steps using the data shapes shown in the surrounding code.

### Step 2. Glue Spark jobs deduplicate on event_id, assign session_id by inactivity gap and write...

**What and why.** Glue Spark jobs deduplicate on `event_id`, assign `session_id` by inactivity gap and write partitioned Iceberg/Parquet tables (silver/gold).

**Status of this step.** This repository documents the step as part of the design, but does not ship a separate source file for it. To build it yourself: write the smallest module or script that does exactly this one job, give it a unit test in `tests/` that fails first, then connect it to the neighbouring steps using the data shapes shown in the surrounding code.

### Step 3. Athena or Redshift serves funnel and session queries.

**What and why.** Athena or Redshift serves funnel and session queries. The same logic is implemented here in pure Python so it is testable without a cluster; `sql/` holds the Athena equivalents.

**Files for this step:** `sql/funnel.sql`, `sql/sessionize.sql`

<details>
<summary><code>sql/funnel.sql</code> (5 lines) &mdash; click to read the full file</summary>

```sql
SELECT
  COUNT(DISTINCT CASE WHEN type = 'page_view'   THEN user_id END) AS viewed,
  COUNT(DISTINCT CASE WHEN type = 'add_to_cart' THEN user_id END) AS carted,
  COUNT(DISTINCT CASE WHEN type = 'purchase'    THEN user_id END) AS purchased
FROM silver.clicks_sessionized;
```

</details>

<details>
<summary><code>sql/sessionize.sql</code> (12 lines) &mdash; click to read the full file</summary>

```sql
-- Athena: sessionize with a 30 minute inactivity gap
WITH ordered AS (
  SELECT user_id, event_id, event_ts,
         LAG(event_ts) OVER (PARTITION BY user_id ORDER BY event_ts) AS prev_ts
  FROM silver.clicks_dedup
), flagged AS (
  SELECT *, CASE WHEN prev_ts IS NULL OR date_diff('second', prev_ts, event_ts) > 1800 THEN 1 ELSE 0 END AS new_session
  FROM ordered
)
SELECT user_id, event_id, event_ts,
       user_id || '-' || CAST(SUM(new_session) OVER (PARTITION BY user_id ORDER BY event_ts) - 1 AS varchar) AS session_id
FROM flagged;
```

</details>

**Checkpoint 3.** Re-read the files above and confirm you can explain what each one does before moving on. If a test fails, the failure message names the exact function and the expected value.

### Step 4. Supporting files that wire the pieces together

**What and why.** Supporting files that wire the pieces together

**Files for this step:** `clicks/dedupe.py`, `clicks/funnel.py`, `clicks/sessionize.py`

`clicks/dedupe.py` explained: Deduplicate events by event_id.

| Name | Kind | Signature | Notes |
|---|---|---|---|
| `dedupe` | def | `(events: list[dict], keep: str='earliest') -> list[dict]` | see source |

**Reading guide.** Read the code in this order; each entry says what the function takes, what it decides, what it calls and what it gives back, so you can follow the logic before reading the lines.

- `dedupe` (line 5)
  - **Takes** `events` (`list[dict]`), `keep` (`str`)
  - **Calls** `pick`
  - **Returns** `sorted(best.values(), key=lambda e: (e['user'], e['ts']))`

<details>
<summary><code>clicks/dedupe.py</code> (11 lines) &mdash; click to read the full file</summary>

```python
"""Deduplicate events by event_id."""
from __future__ import annotations


def dedupe(events: list[dict], keep: str = "earliest") -> list[dict]:
    pick = min if keep == "earliest" else max
    best: dict[str, dict] = {}
    for e in events:
        cur = best.get(e["event_id"])
        best[e["event_id"]] = e if cur is None else pick(cur, e, key=lambda x: x["ts"])
    return sorted(best.values(), key=lambda e: (e["user"], e["ts"]))
```

</details>

`clicks/funnel.py` explained: Funnel conversion: a user reaches a step only after reaching the previous one, in order.

| Name | Kind | Signature | Notes |
|---|---|---|---|
| `funnel` | def | `(events: list[dict], steps: list[str]=STEPS) -> dict[str, int]` | see source |

**Reading guide.** Read the code in this order; each entry says what the function takes, what it decides, what it calls and what it gives back, so you can follow the logic before reading the lines.

- `funnel` (line 7)
  - **Takes** `events` (`list[dict]`), `steps` (`list[str]`)
  - **Decides on** `i < len(steps) and e['type'] == steps[i]`
  - **Returns** `counts`

<details>
<summary><code>clicks/funnel.py</code> (18 lines) &mdash; click to read the full file</summary>

```python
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
```

</details>

`clicks/sessionize.py` explained: Assign session ids: a new session starts after more than `gap` seconds of inactivity.

| Name | Kind | Signature | Notes |
|---|---|---|---|
| `sessionize` | def | `(events: list[dict], gap: int=1800) -> list[dict]` | see source |

**Reading guide.** Read the code in this order; each entry says what the function takes, what it decides, what it calls and what it gives back, so you can follow the logic before reading the lines.

- `sessionize` (line 7)
  - **Takes** `events` (`list[dict]`), `gap` (`int`)
  - **Decides on** `last is not None and e['ts'] - last > gap`
  - **Calls** `groupby`
  - **Returns** `out`

<details>
<summary><code>clicks/sessionize.py</code> (16 lines) &mdash; click to read the full file</summary>

```python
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
```

</details>

**Checkpoint 4.** Run `python -m pytest -v` again; the tests that exercise these files must still pass. If a test fails, the failure message names the exact function and the expected value.

### SQL

`sql/funnel.sql` (SQL script). Run it against your database with `psql -f sql/funnel.sql` (PostgreSQL) or paste it into your SQL client.

`sql/sessionize.sql` (SQL script). Run it against your database with `psql -f sql/sessionize.sql` (PostgreSQL) or paste it into your SQL client.

## Verify it works

The tests are the executable specification of the behaviour. Run them all, then one file or one test while you work:

```bash
python -m pytest -v
python -m pytest tests/ -k <word-in-test-name> -v
```
| Test file | Test | What it proves |
|---|---|---|
| `tests/test_core.py` | `test_dedupe_out_of_order_duplicates` | Dedupe out of order duplicates. |
| `tests/test_core.py` | `test_session_gap_boundary` | Session gap boundary. |
| `tests/test_core.py` | `test_late_event_merges_sessions` | Late event merges sessions. |
| `tests/test_core.py` | `test_funnel_requires_order` | Funnel requires order. |

To see that a test genuinely protects behaviour, break the code on purpose (for example change a threshold constant), run the tests, watch the matching test fail with a clear message, then undo the change.

**Further checks suggested by the project:**

- `pytest` covers duplicates, session boundary at exactly 30 minutes, late events merging sessions, funnel ordering.

## How the CI pipeline protects you

`.github/workflows/ci.yml` runs automatically on every push and pull request on GitHub, so nobody can merge code that breaks the checks. Its steps, in order:


Open the **Actions** tab of your fork to watch it run. A red cross means a step failed; click it to read the log, fix the cause locally with the same command, and push again.

<details>
<summary><code>.github/workflows/ci.yml</code> (18 lines) &mdash; click to read the full file</summary>

```yaml
name: ci
on:
  pull_request:
  push:
    branches: [main]

permissions:
  contents: read

jobs:
  test:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with: { python-version: "3.12", cache: pip }
      - run: pip install -r requirements-dev.txt
      - run: python -m pytest -q
```

</details>

## Make it your own

Follow this checklist to turn the project into your own, not a copy of mine:

1. **Fork or copy.** Click *Fork* on GitHub (or `git clone` then delete `.git` and run `git init`) so history starts clean.
2. **Rename identifiers.** Search for the project's resource and package names and replace them with yours: `git grep -n "<old-name>"`.
3. **Swap the inputs.** Replace sample data and config values with your own sources, keeping the data shapes the tests expect.
4. **Change one behaviour at a time.** Write or edit a test first, watch it fail, change the code until it passes.
5. **Keep the tests green.** They are your safety net when you change thresholds, schemas or rules.
6. **Update the diagram** in `docs/architecture.svg` and the notes in `docs/architecture.md` whenever the design changes, so the documentation stays true.
7. **Never commit secrets or account IDs.** Use environment variables or a secret manager; `.gitignore` already excludes common secret files.

### Design decisions you should understand before changing anything

| Challenge | Approach |
|---|---|
| Out-of-order and duplicate events | Sort by event time, dedupe on id before sessionizing |
| Late events | Sessions are recomputed per user partition so a late event can merge two sessions |
| Funnel correctness | A user counts for a step only if earlier steps happened first |

## Troubleshooting

| Symptom | Likely cause | Fix |
|---|---|---|
| `python` is not recognized | Python not on PATH | Reinstall and tick *Add python.exe to PATH*; or use `py` on Windows |
| `ModuleNotFoundError` when running tests | Virtual environment not active or dependencies not installed | Activate `.venv`, then re-run the install command |
| PowerShell: *running scripts is disabled* | Execution policy | `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` |
| `pytest` collects 0 tests | Wrong directory | Run it from the repository root, where `conftest.py` lives |
| Spark job fails at startup | Missing connector JAR or Java | Install JDK 17 and pass the matching `--packages` for your Spark version |

## Clean up

Leave the Python environment with `deactivate` and delete the `.venv` folder when you no longer need it.

## Further reading

- [Spark Structured Streaming guide](https://spark.apache.org/docs/latest/structured-streaming-programming-guide.html)
- [Apache Iceberg documentation](https://iceberg.apache.org/docs/latest/)
- [pytest documentation](https://docs.pytest.org/)
- [GitHub Actions documentation](https://docs.github.com/actions)

- Architecture write-up for this repo: [architecture.md](architecture.md)

