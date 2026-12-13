"""Explainable suggestions. No system clock, persistence or reservations."""

from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from typing import Literal

from src.engine.load import VERY_BUSY
from src.models.conflict import DayAgenda
from src.models.event import Event
from src.models.free_gap import FreeGap
from src.models.preferences import Preferences


@dataclass(frozen=True)
class Recommendation:
    kind: str
    title: str
    explanation: str
    priority: Literal["low", "medium", "high"] = "low"
    suggested_start: datetime | None = None
    suggested_end: datetime | None = None


def _meal(
    name: str, day: date, start: time, end: time, minutes: int, gaps: list[FreeGap]
) -> Recommendation:
    lower, upper = datetime.combine(day, start), datetime.combine(day, end)
    length = timedelta(minutes=minutes)
    # Closest feasible start to the one that would center the whole meal.
    target = lower + (upper - lower - length) / 2
    target = target.replace(second=0, microsecond=0)
    options = []
    for gap in gaps:
        left = max(lower, gap.start_datetime)
        right = min(upper, gap.end_datetime) - length
        if left <= right:
            options.append(max(left, min(target, right)))
    window = f"{start:%H:%M}–{end:%H:%M}"
    if not options:
        return Recommendation(
            name.lower(),
            f"No {name.lower()} slot",
            f"No free {minutes} min in your {window} window.",
            "medium",
        )
    best = min(options, key=lambda t: (abs(t - target), t))
    return Recommendation(
        name.lower(),
        name,
        f"{minutes} min free near the center of {window}.",
        "low",
        best,
        best + length,
    )


def prepare_day(agenda: DayAgenda, p: Preferences) -> list[Recommendation]:
    day = agenda.load.day
    wake = datetime.combine(day, p.preferred_wake_time)
    first = min(
        (
            item
            for item in agenda.items
            if isinstance(item, Event) and item.start_datetime.date() == day
        ),
        key=lambda item: (item.start_datetime, item.id),
        default=None,
    )
    notes = []
    reason = "Your usual wake time. No fixed event starts tomorrow."
    if first:
        start = first.start_datetime
        commute = p.default_commute_minutes if first.location.strip() else 0
        leave = start - timedelta(minutes=commute)
        required = leave - timedelta(minutes=p.morning_preparation_minutes)
        wake = min(wake, required)
        notes.append(
            Recommendation(
                "first",
                "First commitment",
                first.title,
                "medium",
                start,
                first.end_datetime,
            )
        )
        reason = (
            f"{p.morning_preparation_minutes} min to prepare and {commute} min "
            f"to travel before {start:%H:%M}, or your usual earlier wake time."
        )
        if commute:
            notes.append(
                Recommendation(
                    "leave",
                    "Leave by",
                    f"{commute} min to reach {first.location} by {start:%H:%M}.",
                    "medium",
                    leave,
                )
            )
    bed = wake - timedelta(minutes=p.preferred_sleep_minutes)
    notes.extend(
        [
            Recommendation("wake", "Wake up", reason, "medium", wake),
            Recommendation(
                "bed",
                "Bedtime",
                f"Allows {p.preferred_sleep_minutes / 60:g} hours before wake-up.",
                "medium",
                bed,
            ),
            _meal(
                "Lunch",
                day,
                p.lunch_window_start,
                p.lunch_window_end,
                p.lunch_duration_minutes,
                agenda.gaps,
            ),
            _meal(
                "Dinner",
                day,
                p.dinner_window_start,
                p.dinner_window_end,
                p.dinner_duration_minutes,
                agenda.gaps,
            ),
        ]
    )
    if agenda.gaps:
        longest = max(agenda.gaps, key=lambda g: g.duration_minutes)
        notes.append(
            Recommendation(
                "longest",
                "Longest free block",
                f"{longest.duration_minutes:g} uninterrupted waking minutes.",
                "low",
                longest.start_datetime,
                longest.end_datetime,
            )
        )
    if agenda.load.load_percent >= VERY_BUSY:
        notes.insert(
            0,
            Recommendation(
                "busy",
                "Heavy schedule",
                f"{agenda.load.load_percent:.0f}% occupied. Keep some time free.",
                "high",
            ),
        )
    return notes
