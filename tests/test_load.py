from datetime import date, datetime, timedelta

import pytest

from src.engine.free_gaps import find_free_gaps
from src.engine.load import DayLoad, day_load, summarize_load
from src.models.event import Event
from src.models.reminder import Reminder

WAKE = datetime(2026, 12, 13, 10)
BED = WAKE + timedelta(hours=16)


@pytest.mark.parametrize(
    "intervals,hours",
    [
        ([], 0),
        ([(0, 16)], 16),
        ([(2, 4), (3, 5)], 3),
        ([(13, 17)], 3),
    ],
)
def test_load(intervals: list, hours: int) -> None:
    events = [
        Event(
            id=a,
            title="Event",
            start_datetime=WAKE + timedelta(hours=a),
            end_datetime=WAKE + timedelta(hours=b),
            created_at=WAKE,
            updated_at=WAKE,
        )
        for a, b in intervals
    ]
    bell = Reminder(
        id=1, title="Bell", reminder_datetime=WAKE, created_at=WAKE, updated_at=WAKE
    )
    result = day_load(WAKE, BED, find_free_gaps([*events, bell], WAKE, BED))
    assert result.occupied_minutes == hours * 60
    assert result.free_minutes == (16 - hours) * 60
    assert result.load_percent == hours / 16 * 100


def test_week_and_thresholds() -> None:
    days = [
        DayLoad(date(2026, 12, index + 1), 100, n, 100 - n)
        for index, n in enumerate([0, 50, 75, 85, 100, 0, 100])
    ]
    summary = summarize_load(days)
    assert summary.average == pytest.approx(410 / 7)
    assert summary.busiest == days[4] and summary.lightest == days[0]
    assert [d.label for d in days[:4]] == ["Light", "Moderate", "Busy", "Very busy"]
