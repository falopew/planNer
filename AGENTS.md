# PlanLayer development rules

## Project and scope

PlanLayer is a smart personal calendar and life-planning portfolio project.
The GitHub repository is named `planNer`; the product is named PlanLayer.
Read `docs/PRODUCT_SPEC.md` before changing application behavior.

Milestone 0 supplies packaging, SQLite initialization/health checks and tests.
Milestone 1 supplies persistent Fixed Event CRUD. Milestone 2 adds only persistent
Reminder CRUD and a mixed chronological display. Milestone 3 adds read-only
Today/Tomorrow, selected-day and Monday–Sunday week agendas. Milestone 4 adds
shared Event/Reminder recurrence with virtual occurrences and additive SQLite upgrades.
A roadmap is
not authorization to implement it. Complete only the milestone requested.
V1 work for Milestones 6–13 belongs on `v1-milestones-6-13`, with a Pull Request
against `main`. Do not commit to main or merge the PR automatically.
Do not introduce LLM/AI functionality, external calendar integrations,
authentication, background notification infrastructure, or other future scope
without an explicit request.

## Non-negotiable domain rules

- Fixed Events have a start and end datetime and occupy calendar time.
- Flexible Tasks have a deadline and positive estimated duration. An unscheduled
  task occupies no time. Scheduling creates an explicit linked time block;
  the deadline itself is never treated as a reservation.
- Reminders have a reminder datetime, occupy no time, and never cause conflicts.
  Exclude them from busy intervals, free-gap subtraction, and load calculations.
- Keep Reminder dataclasses, the reminders table and ReminderRepository separate
  from Events. A reminder has no start/end/duration fields. Do not turn it into
  a zero-duration event. Display composition must preserve its distinct type.
- Reminder range queries use `start <= reminder_datetime < end`. Multiple
  reminders at the same time and reminders inside events are valid.
- Milestone 2 adds no dismissal/completion state, notifications, recurrence,
  scheduling, load or gap calculations. Reminders are in-app information only.
- Use half-open intervals `[start, end)`. Adjacent intervals do not overlap.
- Events require `end > start`. Milestones 1–5 use local naive datetimes
  everywhere, including creation/update timestamps. Reject timezone-aware input.
  Do not add timezone conversion or UTC storage without a later request.
- Preserve the distinction between fixed-event conflicts and task-block
  collisions. Never silently move fixed events or overwrite task placements.
- Expand recurring events only within a bounded query window; include
  occurrences that start before the window but overlap it.
- Timezone support remains future work. The local-naive rule above
  supersedes the original specification's timezone proposal for this milestone.
- Recommendations and scheduling must be deterministic and explainable.
  Inject the current time into algorithms instead of reading the clock inside them.

- Calendar UI calls ScheduleService only; it must not query repositories or
  duplicate date-range filtering. Expand once per requested week and group in services.
- Day ranges are midnight to next midnight; weeks are Monday to next Monday.
  Include overlapping events, with reminders selected by their single timestamp.
  Sort by original start/reminder time, then Event before Reminder, then ID.
- Calendar navigation is read-only. Preserve event/reminder CRUD under Quick add.
  No grid, inline editing, recurrence, conflicts, analytics or scheduling in M3.

## Recurrence rules (Milestone 4)

- Store one base row plus nullable canonical RRULE, never generated occurrences.
- Share `src/engine/recurrence.py` between Events and Reminders. Support daily,
  weekdays, weekly/selected weekdays, monthly, positive intervals and inclusive
  end dates only. No COUNT, yearly patterns, exceptions or per-occurrence edits.
- Base start/reminder datetime is DTSTART; do not duplicate it in the rule.
  UNTIL is local end-of-day. Monthly dates absent from a month are skipped.
- Validate rules in services before writes. UI uses shared structured controls;
  it must never construct raw RRULE syntax.
- Calendar copies retain the source ID. Stable occurrence identity is
  (item type, source ID, occurrence start), not ID alone. Never persist copies.
- Expand only finite windows, looking backwards by Event duration to include
  overnight/long overlaps. Reminders still have no end/duration fields.
- Whole-series edit/delete only. Removing recurrence preserves the one-time base.
- `database/migrations.py` adds missing nullable recurrence columns without
  deleting rows. Keep initialization idempotent; never ask users to erase the DB.
  This is explicit additive migration debt, not a general migration framework.

## Conflict detection (Milestone 5)

- Detect conflicts only between expanded Fixed Event occurrences. Never include
  Reminders. Adjacent half-open intervals do not conflict.
- Keep the detector pure in `src/engine/conflicts.py`; services compose results
  and UI only renders them. No writes, schema changes or automatic rescheduling.
- Identify occurrences by source ID plus start datetime. Distinct occurrences
  of a long series can conflict; repeated copies of one occurrence cannot.
- Clip overlap to the requested view. Count each unordered pair once per view,
  including once per week for multi-day overlaps. Preserve deterministic ordering.
- This milestone excludes free-gap/load calculations, tasks and recommendations.

## V1 (M6–M13)

- See docs/PRODUCT_SPEC.md for the current acceptance criteria. Keep naive
  local times and separate calendar dates from potentially overnight awake windows.
- Include accepted task blocks in conflicts, free gaps, load, meal availability
  and insights. Keep deadline-only tasks and reminders out of occupancy.
- Schedule only with explicit confirmation, rechecking availability under
  SQLite's writer lock. Never materialize suggestions as events.
- Keep one settings row. Preserve the M5 schema fixture and existing user data.
- Run the full regression suite, both Ruff checks and pip check per milestone.

## Stack and boundaries

Target Python 3.12+, Streamlit, SQLite, SQLAlchemy, pandas, Plotly,
python-dateutil, pytest, and ruff. Introduce dependencies only when a requested
implementation needs them; do not add frameworks speculatively.

Planned layers:

- `app.py`: Streamlit presentation entry point.
- `src/ui/`: Streamlit forms/cards; calls services, never database sessions.
- `src/services/`: application use cases, orchestration, transactions.
- `src/models/`: plain dataclasses. EventService and ReminderService validate
  their own input using small shared validators in `src/services/validation.py`.
- `src/engine/`: pure recurrence and scheduling
  algorithms; no Streamlit, SQLAlchemy, database access or network calls.
- `src/database/`: SQLAlchemy mappings, queries and session setup.

The requested foundation uses a literal `src` package.
`src/utils/time_utils.py` centralizes day/week boundaries.
ORM models and concrete repositories live under
`src/database/`; repository write operations own short-lived transactions.
UI calls services; services use domain algorithms and persistence.
Persistence must not import UI. Domain must not import services or persistence.
Keep ORM objects inside persistence/service boundaries; pass plain domain data
to algorithms and views. Keep pandas and Plotly in reporting/presentation;
do not make scheduling depend on DataFrames.

Do not put core business logic, SQL queries, recurrence expansion, conflict
detection or scheduling decisions inside Streamlit code. Streamlit reruns must
not repeat writes: mutate only through explicit user actions and service calls.

## Implementation style

- Write readable Python with type hints on function signatures.
- Prefer small functions, explicit names and straightforward data structures.
- Use dataclasses or similarly simple typed models where helpful.
- Avoid generic repository frameworks, dependency-injection containers,
  unnecessary inheritance, microservices and premature optimization.
- Explain non-obvious domain decisions, not obvious syntax.
- Validate in services/domain even when UI validation exists.
- Use explicit transaction boundaries and rollback on failed multi-step writes.
- Keep `initialize_database` and its health check working. `create_all` may add
  missing implemented tables; it must not drop data. Do not add Alembic yet.
- Do not commit secrets, local SQLite databases, caches or generated reports.
- Preserve unrelated user changes; inspect the working tree before editing.
- Keep documentation synchronized with intentional behavior changes.
  Ask for direction when a requested change would contradict a core invariant.

## Verification

For implemented algorithms, add pytest tests for normal cases and boundaries:
adjacency, overlap, containment, midnight, empty calendars, merged busy
intervals, recurrence limits, timezone/DST transitions, reminders excluded from
occupancy, task deadlines, insufficient capacity, and deterministic tie-breaking.
Test load/analytics to ensure overlapping blocks are not double-counted.

Use pure unit tests for domain algorithms and isolated temporary SQLite
databases for persistence/service integration tests. Never test against user data.
Do not require network access or a running Streamlit server for algorithm tests.

Once tooling exists, run the relevant tests, `ruff check .`, and
`ruff format --check .`; run the full suite when shared behavior changes.
Do not claim checks passed if they were not run. Documentation-only changes
require consistency and scope review, not application tests or new test tooling.

## Handoff

State what changed, which files were affected, the verification performed, and
any remaining limitations or design decisions. Keep the project simple enough
for a university student to explain the data model, algorithm tradeoffs and
layer boundaries in a technical interview.
