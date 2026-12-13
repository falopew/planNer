# PlanLayer

A single-user, local calendar for deciding **what fits before a deadline**.
A reminder to send a message should not consume an hour. An assignment should
not reserve an afternoon until you choose when to work on it. PlanLayer keeps
those two promises separate from the commitments already on your calendar.

## Use V1

- **Today** — waking-hour load, free intervals, next item, chronological agenda,
  conflicts and Preparing Tomorrow (wake, bedtime, commute, meals, longest gap).
- **Calendar** — read-only Day and Monday–Sunday Week. See recurring occurrences,
  overnight commitments, pairwise conflicts and accepted work.
- **Quick add** — create events, reminders or tasks. Scroll below the event or
  reminder editor to edit or delete a stored item. Changes to a series apply
  to the whole series. Cancel is safe; deletion requires confirmation.
- **Tasks** — manage deadlines, priority, estimates and optional splitting.
  Preview a plan for one task or the best fit across active tasks. Reject,
  accept, unschedule future blocks, complete, cancel or restore.
- **Insights** — 7 or 30 days including today, daily load, category distribution,
  free time, reminder count, task outcomes and completion among tasks due.
- **Settings** — one local profile for sleep, wake-up, preparation, commute and
  preferred lunch and dinner windows. Settings guide planning; they do not create events.

## Install and run

Python 3.12+ with pip and Git. Example for this review branch in Windows PowerShell:

```powershell
git clone https://github.com/falopew/planNer.git
cd planNer
git switch v1-milestones-6-13
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e ".[dev]"
.\.venv\Scripts\python.exe -m streamlit run app.py
```

After merge, use main instead. On macOS/Linux, from the checkout:

```sh
python3.12 -m venv .venv
. .venv/bin/activate
python -m pip install -e ".[dev]"
python -m streamlit run app.py
```

Open http://localhost:8501. Stop with Ctrl+C. Use the same folder after a restart.
Each checkout has its own ignored `data/planlayer.db`. Back up important data with
the app stopped before upgrading. Startup adds missing tables and nullable recurrence
columns, preserves existing rows and creates the default profile only if absent.
No database reset is needed.

## Why these suggestions?

Streamlit pages call services; services combine plain data from SQLAlchemy/SQLite
repositories with pure Python engines. python-dateutil expands bounded RRULEs
(daily, weekdays, weekly or selected days, monthly, intervals and inclusive end dates).
Only the base item is stored. Plotly renders the charts. pandas is available
in the project stack but is not required by the algorithms.

Sort and merge occupied intervals during waking hours. Their complement is free
time. Load is occupied minutes divided by awake minutes, as a percentage.
The scheduler tries a whole block first, then optional splits, stopping at the
earlier of the deadline and a 7/14/30-day horizon. It prefers quarter-hour starts
when they fit. Each proposal explains its timing and score: 40% urgency, 30%
priority, 20% gap fit, 10% lighter day. Nothing is reserved without acceptance.
A changed plan can be rejected at save time: generate a fresh preview.
See [architecture and exact scoring](docs/ARCHITECTURE.md).

## Verify

From a shell with the project environment activated, or substitute the explicit
Windows interpreter above:

```sh
python -m pytest
python -m ruff check .
python -m ruff format --check .
python -m pip check
```

Tests use temporary databases, including M3 and M5 upgrades and a full V1 week.
See the [3–5 minute demo and manual checks](docs/DEMO_GUIDE.md),
[product specification](docs/PRODUCT_SPEC.md) and [contributor rules](AGENTS.md).

## Limits and future ideas

Local naive wall times only, no DST/travel conversion. In-app reminders are not
notifications. No accounts, sync, LLM, calendar grid, yearly recurrence, single
occurrence edits or optimization solver. Planning is a heuristic, not time tracking.
An event created in the editor uses one date; overnight events supplied through
the service retain their dates on edit. The schedule can change while previewing.
Preferences and edits affect historical calculations; accepted blocks do not
move automatically. Future directions include recurrence exceptions, versioned
history, explicit timezone migration and comparing alternative schedules.
