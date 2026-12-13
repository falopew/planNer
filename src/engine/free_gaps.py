"""Compute free intervals in a bounded local window. No persistence."""

from collections.abc import Iterable
from datetime import datetime

from src.models.event import Event
from src.models.free_gap import FreeGap
from src.models.reminder import Reminder


def busy_intervals(
    items: Iterable[Event | Reminder], start: datetime, end: datetime
) -> list[tuple[datetime, datetime]]:
    """Clip and merge the union, including touching intervals."""
    if start.tzinfo is not None or end.tzinfo is not None or end <= start:
        raise ValueError("Use a positive local-naive planning window.")
    clipped = []
    for item in items:
        if isinstance(item, Reminder):
            continue
        lower, upper = item.start_datetime, item.end_datetime
        if lower.tzinfo is not None or upper.tzinfo is not None or upper <= lower:
            raise ValueError("Use positive local-naive intervals.")
        if lower < end and upper > start:
            clipped.append((max(start, lower), min(end, upper)))
    merged: list[tuple[datetime, datetime]] = []
    for lower, upper in sorted(clipped):
        if merged and lower <= merged[-1][1]:
            left, right = merged[-1]
            merged[-1] = left, max(right, upper)
        else:
            merged.append((lower, upper))
    return merged


def find_free_gaps(
    items: Iterable[Event | Reminder], start: datetime, end: datetime
) -> list[FreeGap]:
    gaps = []
    cursor = start
    for lower, upper in busy_intervals(items, start, end):
        if cursor < lower:
            gaps.append(FreeGap(cursor, lower))
        cursor = upper
    if cursor < end:
        gaps.append(FreeGap(cursor, end))
    return gaps
