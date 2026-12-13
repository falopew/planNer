"""Historical planning metrics, not time tracking or performance ratings."""

from collections import defaultdict
from dataclasses import dataclass
from datetime import date, datetime, timedelta

from src.engine.free_gaps import busy_intervals, find_free_gaps
from src.engine.load import LoadSummary, day_load, summarize_load
from src.engine.planning_day import awake_window
from src.models.event import Event
from src.models.items import CalendarItem, Occupant
from src.models.preferences import Preferences
from src.models.reminder import Reminder
from src.models.task import CLOSED, FlexibleTask, TaskBlock
from src.utils.time_utils import get_day_bounds


@dataclass(frozen=True)
class Report:
    load: LoadSummary
    fixed_minutes: float
    task_minutes: float
    categories: dict[str, float]
    reminders: int
    completed: int
    active: int
    cancelled: int
    finished_in_period: int

    @property
    def free_minutes(self) -> float:
        return sum(d.free_minutes for d in self.load.days)

    @property
    def occupied_minutes(self) -> float:
        return sum(d.occupied_minutes for d in self.load.days)

    @property
    def empty(self) -> bool:
        return not any(
            (
                self.occupied_minutes,
                self.reminders,
                self.completed,
                self.active,
                self.cancelled,
                self.finished_in_period,
            )
        )


def _minutes(items: list[Occupant], start: datetime, end: datetime) -> float:
    return sum(
        (b - a).total_seconds() / 60 for a, b in busy_intervals(items, start, end)
    )


def analyze(
    first: date,
    count: int,
    preferences: Preferences,
    items: list[CalendarItem],
    tasks: list[FlexibleTask],
) -> Report:
    start = get_day_bounds(first)[0]
    end = start + timedelta(days=count)
    reminders = sum(
        isinstance(i, Reminder) and start <= i.reminder_datetime < end for i in items
    )
    occupants = [i for i in items if not isinstance(i, Reminder)]
    grouped: dict[str, list[Occupant]] = defaultdict(list)
    for item in occupants:
        grouped[item.category].append(item)
    fixed = [i for i in occupants if isinstance(i, Event)]
    blocks = [i for i in occupants if isinstance(i, TaskBlock)]
    categories: dict[str, float] = defaultdict(float)
    days = []
    event_time = task_time = 0.0
    for offset in range(count):
        bounds = awake_window(first + timedelta(days=offset), preferences)
        gaps = find_free_gaps(occupants, *bounds)
        days.append(day_load(*bounds, gaps))
        event_time += _minutes(fixed, *bounds)
        task_time += _minutes(blocks, *bounds)
        for category, entries in grouped.items():
            if minutes := _minutes(entries, *bounds):
                categories[category] += minutes

    # Count task outcomes in the same due-date cohort, not all-time backlog.
    cohort = [t for t in tasks if start <= t.deadline < end]
    return Report(
        summarize_load(days),
        event_time,
        task_time,
        dict(categories),
        reminders,
        sum(t.status == "completed" for t in cohort),
        sum(t.status not in CLOSED for t in cohort),
        sum(t.status == "cancelled" for t in cohort),
        sum(
            t.completed_at is not None and start <= t.completed_at < end for t in tasks
        ),
    )
