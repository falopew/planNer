from datetime import UTC, datetime, timedelta

import pytest

from src.engine.free_gaps import find_free_gaps
from src.models.event import Event
from src.models.free_gap import FreeGap
from src.models.reminder import Reminder

START = datetime(2026, 11, 4)
END = START + timedelta(days=1)


def at(hour: int) -> datetime:
    return START + timedelta(hours=hour)


def event(start: int, end: int) -> Event:
    return Event(
        id=1,
        title="Block",
        start_datetime=at(start),
        end_datetime=at(end),
        created_at=START,
        updated_at=START,
    )


def test_empty_or_reminder_only() -> None:
    bell = Reminder(
        id=1, title="Bell", reminder_datetime=at(12), created_at=START, updated_at=START
    )
    for items in ([], [bell], [event(-1, 0), bell, event(24, 25)]):
        assert find_free_gaps(items, START, END) == [FreeGap(START, END)]


def test_unsorted_overlapping_nested_duplicate_and_adjacent() -> None:
    items = [event(11, 13), event(9, 12), event(10, 11), event(13, 14), event(9, 12)]
    assert find_free_gaps(items, START, END) == [
        FreeGap(START, at(9)),
        FreeGap(at(14), END),
    ]


def test_clip_overnight_and_full_day() -> None:
    assert find_free_gaps([event(-2, 3), event(20, 26)], START, END) == [
        FreeGap(at(3), at(20))
    ]
    assert not find_free_gaps([event(-1, 25)], START, END)


def test_minimum_is_inclusive_with_custom_window() -> None:
    gaps = find_free_gaps(
        [event(9, 10), event(12, 13)], at(8), at(15), timedelta(hours=2)
    )
    assert gaps == [FreeGap(at(10), at(12)), FreeGap(at(13), at(15))]
    assert gaps[0].duration == timedelta(hours=2)


@pytest.mark.parametrize(
    "start,end", [(START, START), (END, START), (START.replace(tzinfo=UTC), END)]
)
def test_invalid_range(start: datetime, end: datetime) -> None:
    with pytest.raises(ValueError):
        find_free_gaps([], start, end)


def test_invalid_duration() -> None:
    with pytest.raises(ValueError):
        find_free_gaps([], START, END, timedelta(seconds=-1))
    with pytest.raises(ValueError):
        find_free_gaps([event(9, 9)], START, END)
