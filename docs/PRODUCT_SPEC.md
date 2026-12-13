# PlanLayer V1 — product specification

PlanLayer is a local planner for one person. The repository is named planNer.
The product answers four questions: what is fixed, how much time is free,
how should I prepare for tomorrow, and when could my work fit? All decisions
are deterministic. There is no AI service, external account or synchronization.

## Product contract

| Concept | Required timing | Calendar behavior |
| --- | --- | --- |
| Fixed event | Local start and later end | Occupies time. Overlaps allowed and flagged. |
| Reminder | One local instant | Always non-blocking, including inside events. No alarms. |
| Flexible task | Deadline and positive whole-minute estimate | No reservation until a proposal is accepted. |
| Task block | Task reference, accepted start and end | Occupies time; distinct from an event. |
| Preferences | One profile | Shapes analysis and proposals. Never a reservation. |

Dates and audit timestamps are naive local times. All windows are half-open:
an event overlaps if start < upper and end > lower, a reminder is included if
lower ≤ instant < upper. Adjacent commitments do not conflict. Inputs are
validated in services or domain code. Titles are trimmed, nonblank and at most
200 characters. Empty categories become Other. No timezone/DST conversion.

## Screens

**Today** displays the date, occupied percentage, available waking time, the
next item starting today, a chronological agenda, conflicts, free gaps and
Preparing Tomorrow. Tomorrow opens Calendar for the next day.
**Calendar** has Day and Monday–Sunday Week agendas with date navigation.
Dates are midnight to midnight; overnight intervals keep their real endpoints.
Ties order events, then blocks, then reminders, then record ID. The week
reports a multi-day pair once. A later conflicting event never moves work.
**Quick add** opens an editor independently of navigation. Event and reminder
lists show base records, with actions to edit or delete a whole series.
Deletion is confirmed. Task editing and schedule decisions live in **Tasks**.
**Insights** analyzes the last 7 or 30 dates including today. **Settings**
edits the local profile. Browsing, recommendations and rejection do not
change saved records.

## Planning policy

- Defaults: wake 08:00, sleep 480 min, preparation 45 min, commute 30 min,
  lunch 12:00–14:00 for 45 min and dinner 18:00–21:00 for 60 min.
  Sleep is 1–20 hours, travel and preparation 0–1,440 minutes each. Positive
  meals must fit their same-date windows. These bounds are product rules,
  not medical guidance.
- A planning day runs from its wake time to next wake minus sleep. With
  10:00 wake and 8 h sleep that is 10:00 to 02:00 the next date. Plans
  outside this range remain visible but do not increase waking load.
- Merge clipped busy intervals including touching ones, then subtract them
  from the waking interval. Count overlaps once. Load = 100 × union minutes
  / waking minutes. Light <50%, moderate from 50%, busy from 75%, very busy
  from 85%. Week summaries show mean, busiest and lightest days.
- For tomorrow's first event start, deduct preparation and commute (only with
  a location), taking the earlier of required and preferred wake. Bedtime is
  wake minus sleep. Show departure where applicable. Choose the nearest
  feasible centered time in each meal window or explain why none fits.
  Show the longest free interval if present and flag load ≥85%. Advice
  is informational and never creates bookings or changes the waking profile.
- Tasks have low/medium/high priorities, 1–43,200 estimated minutes and
  optional splitting with a minimum from 1 through the estimate. Deadlines in
  the past are permitted but not schedulable. Pending, partially scheduled
  and scheduled reflect accepted minutes; completed and cancelled override
  those states. Restoring recalculates status. Completion/cancellation keep
  started blocks and release unstarted ones. Unscheduling one future block
  recalculates progress. Deleting a task deletes all its blocks.
- Suggest within waking gaps and before the deadline over 7, 14 or 30 days.
  Prefer whole sessions, then optional splits with no undersized remainder.
  Rank by urgency, priority, fit and day load. See [exact scoring and
  transactional acceptance](ARCHITECTURE.md). The user reviews one task
  per suggestion. No partial writes, automatic rescheduling or optimality claim.
- Insights counts planned time, not observed effort. Total occupied minutes
  use a union. Type and category unions may overlap. Count reminder occurrences
  by timestamp, task completions by completed_at and pending/completion rate
  for tasks due in the period, excluding cancellations from the denominator.
  History uses current preferences, status and records; it is not immutable.

## Persistence and integration

Python 3.12+, Streamlit, SQLAlchemy, SQLite, python-dateutil and Plotly.
Plain typed values cross layers. UI calls application services; services call
pure engines and repositories. No ORM in rendering or engine code.
See [architecture](ARCHITECTURE.md) for flow, complexity and tradeoffs.

SQLite lives at data/planlayer.db. Foreign keys are enabled per connection.
Five tables: events, reminders, user_preferences (id=1), flexible_tasks and
task_blocks (many-to-one with cascading deletion). The first two retain their
M5 schema. Missing tables are created additively. The small migration routine
adds missing nullable recurrence_rule columns on older databases and seeds
the profile if missing. Repeated runs preserve settings, rows, indexes and
RRULEs. No automatic resets or destructive migrations.

Events and reminders store one base row with optional canonical RRULE, never
occurrence rows. DTSTART is the base local timestamp. The supported subset is
daily, weekdays, weekly/selected weekdays and monthly with positive interval
and optional inclusive end date (UNTIL at 23:59:59). Missing monthly dates
are skipped. Expansion is bounded, preserves duration and looks back far
enough for overnight overlap. Identity is item type, source ID and start.
Removing recurrence leaves the base as one item. No individual exceptions.

## V1 milestones and acceptance

M0–M5 established foundation, fixed events, reminders, day/week views,
recurrence and conflict detection. The V1 sequence supersedes the earlier
full-day free-gap experiment and the original single-block task proposal.

| Stage | Scope | Main verification |
| --- | --- | --- |
| M6 | Preferences | M5 upgrade, startup, validation, restart and midnight |
| M7 | Awake free gaps | Clip, merge, adjacency, overnight series, empty/full |
| M8 | Day and week load | Union minutes, thresholds, ties and average |
| M9 | Preparing Tomorrow | Travel, bedtime, missing meals and read-only advice |
| M10 | Flexible tasks | CRUD, split policy, status, persistence and deletion |
| M11 | Scheduler | Determinism, stale protection, acceptance, release and conflicts |
| M12 | Insights | Recurrence, task time, categories, query count and no writes |
| M13 | Product experience | End-to-end week, navigation, accessible labels and demo |

Future possibilities (not V1 commitments): timezone migration, notification
delivery, calendar integrations, exceptions, snapshots and optimization.
No cloud backend, multi-user features, drag-and-drop or mobile app.
