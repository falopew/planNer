# PlanLayer V1 | Architecture for a walkthrough

## Where to start

Imagine a lecture, a reminder during that lecture and an assignment due Thursday.
The lecture reserves two hours. The reminder occupies none. The deadline reserves
nothing either. Only after the student accepts a proposed session does the work
use calendar capacity.

- **Streamlit** (`app.py`, `src/ui`) collects input and renders plain results.
  A preview lives only in the browser session; reruns are not commands to save.
- **Services** validate requests, choose bounded ranges and orchestrate reads
  and explicit writes. ScheduleService supplies the same occurrences to all views.
- **Models and engines** use immutable Python records and deterministic functions.
  They do not open databases, import Streamlit or read the clock. Pass in “now”.
- **Repositories** use SQLAlchemy sessions and SQLite. Event and reminder stores
  are independent. Task blocks reference their task. The singleton preferences
  row has a constrained primary key. Foreign keys are enabled per connection.

## What the algorithms see

Calendar dates run midnight to midnight, weeks start Monday, and every interval
is half-open. A meeting can start exactly as a lecture ends. For recurrence,
store a base record and optional local RRULE. Skip whole cycles near the query
window and expand only relevant occurrences, looking back by the event duration.
Identify an occurrence by type, source ID and start. A sorted conflict scan emits
overlapping pairs once, clipping to the displayed range. Two events and a task
can generate three pair warnings, but they do not triple occupied time.

A planning day begins at wake and ends at next wake minus preferred sleep.
The bounded query includes any after-midnight tail. Clip events and accepted
blocks to that window, sort and merge overlapping or touching intervals in
O(n log n), then list the gaps in linear time. Free minutes are the length
of that complement. Load = 100 × (awake − free) / awake. Summaries choose
the earliest tied maximum/minimum. Weekly views fetch once and group in memory.

For tomorrow, take the earliest fixed event **starting** that date. Deduct
preparation and, only with a location, commute. Never move the preferred wake
later. Subtract sleep to get bedtime. For each meal, intersect free gaps with
its window and choose the feasible start nearest the centered start, rounding
the ideal start down to the minute. Report a missing slot instead of booking
anything. Also report the longest gap and a warning at 85% load.

## Why did the scheduler pick this time?

PlanLayer uses an explainable heuristic scheduler rather than a full optimization
solver. The horizon is now plus 7, 14 or 30 days, including the remainder of
yesterday's awake window if applicable. Ignore expired tasks. Intersect with
each deadline, round a start up to a minute and prefer the next quarter-hour
if the block still fits. The first choice is one whole block. If that fails
and splitting is allowed, take the largest gaps first, breaking ties by lighter
day and earlier time. Reserve the minimum for every later block before filling
the current one. Never propose just part of the remaining estimate.

Each block has a score from 0 to 1:

| Weight | Term | Normalization |
| --- | --- | --- |
| 0.40 | Urgency | 1 / (1 + fractional days until deadline) |
| 0.30 | Priority | low 0, medium 0.5, high 1 |
| 0.20 | Fit | block minutes / whole usable minutes in the clipped gap |
| 0.10 | Lighter day | 1 − current occupied fraction of waking time |

Whole-block alternatives rank by score then earliest start. For one task,
priority and urgency are constants; they affect competition between tasks.
Best fit across active tasks ranks feasible plans by mean block score, then
earlier deadline and task ID. It previews **one task at a time**. Re-run after
acceptance. This is not a guarantee that all tasks can fit.

Reject discards the preview. Accept takes SQLite's writer lock, checks current
time, task and profile, re-reads availability and repeats the decision at the
original scoring instant. Only an identical, still-future proposal is saved.
Blocks and status commit together or roll back together. Later conflicts warn
without automatic movement. Unscheduling removes one future block and recomputes
status. Completion/cancellation release blocks that have not started; started
blocks remain, including the rest of a currently running block. Deletion removes
all linked blocks. Edits to timing require a task with no blocks.

## Reporting and tradeoffs

Insights uses one bounded occurrence snapshot, a range query for tasks due or
completed, and batched block loading. Occupied totals are unions; type/category
unions are separate, not additive. Reminders use calendar dates. Outcomes
use completion timestamps, and completion percentage uses the due-date cohort
excluding cancellations. This measures recorded plans, not time actually spent.
Changing settings or past data changes the report. SQLite and naive local time
are deliberately small, single-user choices, not a distributed calendar design.
