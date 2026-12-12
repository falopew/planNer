"""Complement of occupied time in one finite local window."""

from collections.abc import Iterable
from datetime import datetime, timedelta

from src.models.event import Event
from src.models.free_gap import FreeGap
from src.models.reminder import Reminder


def find_free_gaps(
    items: Iterable[Event | Reminder],
    start: datetime,
    end: datetime,
    minimum_duration: timedelta = timedelta(),
) -> list[FreeGap]:
    """Return maximal free intervals after clipping expanded events to [start, end)."""
    if start.tzinfo is not None or end.tzinfo is not None or end <= start:
        raise ValueError("Use a positive local-naive planning range.")
    if minimum_duration < timedelta():
        raise ValueError("Minimum duration cannot be negative.")

    busy = []
    for item in items:
        if not isinstance(item, Event):
            continue
        lower, upper = item.start_datetime, item.end_datetime
        if lower.tzinfo is not None or upper.tzinfo is not None or upper <= lower:
            raise ValueError("Events require positive local-naive intervals.")
        if lower < end and upper > start:
            busy.append((max(start, lower), min(end, upper)))

    gaps = []
    cursor = start
    for lower, upper in sorted(busy):
        if lower > cursor and lower - cursor >= minimum_duration:
            gaps.append(FreeGap(cursor, lower))
        # Merge overlaps and adjacency in place; nested events never rewind time.
        cursor = max(cursor, upper)
    if cursor < end and end - cursor >= minimum_duration:
        gaps.append(FreeGap(cursor, end))
    return gaps
