from datetime import datetime, time, timedelta
from pathlib import Path

import pytest

from src.database.db import initialize_database
from src.database.reminder_repository import ReminderRepository
from src.database.repositories import EventRepository
from src.engine.free_gaps import find_free_gaps
from src.models.event import Event, EventInput
from src.models.preferences import Preferences
from src.models.reminder import Reminder
from src.services.event_service import EventService
from src.services.reminder_service import ReminderService
from src.services.schedule_service import ScheduleService

BASE = datetime(2026, 12, 13)


def at(hour: int) -> datetime:
    return BASE + timedelta(hours=hour)


def event(a: int, b: int) -> Event:
    return Event(
        id=a,
        title="Work",
        start_datetime=at(a),
        end_datetime=at(b),
        created_at=BASE,
        updated_at=BASE,
    )


@pytest.mark.parametrize(
    "events,expected",
    [
        ([], [(8, 24)]),
        ([(10, 12)], [(8, 10), (12, 24)]),
        ([(15, 17), (10, 12)], [(8, 10), (12, 15), (17, 24)]),
        ([(10, 12), (11, 13), (11, 12)], [(8, 10), (13, 24)]),
        ([(9, 11), (11, 14)], [(8, 9), (14, 24)]),
        ([(1, 8), (24, 25)], [(8, 24)]),
        ([(-1, 10), (23, 25)], [(10, 23)]),
        ([(7, 25)], []),
    ],
)
def test_merged_gaps(events: list, expected: list) -> None:
    bell = Reminder(
        id=1, title="Bell", reminder_datetime=at(14), created_at=BASE, updated_at=BASE
    )
    gaps = find_free_gaps([bell, *(event(a, b) for a, b in events)], at(8), at(24))
    assert [(g.start_datetime, g.end_datetime, g.duration_minutes) for g in gaps] == [
        (at(a), at(b), 60 * (b - a)) for a, b in expected
    ]


def test_sunday_planning_tail_and_recurring_event(tmp_path: Path) -> None:
    engine = initialize_database(tmp_path / "week.db")
    events = EventService(EventRepository(engine))
    service = ScheduleService(
        events,
        ReminderService(ReminderRepository(engine)),
        Preferences(preferred_wake_time=time(10)),
    )
    events.create_event(
        EventInput(
            title="Night",
            start_datetime=at(0),
            end_datetime=at(1),
            recurrence_rule="FREQ=DAILY",
        )
    )
    agenda = service.get_day_agenda(BASE.date())
    assert len(agenda.items) == 1
    assert [g.duration_minutes for g in agenda.gaps] == [840, 60]
    assert agenda.load.occupied_minutes == 60
    week = service.get_week_agenda(BASE.date()).load
    assert week.days[-1] == agenda.load
    assert week.average == pytest.approx(100 * 2 / (16 * 7))
    assert service.get_week_agenda(BASE.date()).gaps[BASE.date()] == agenda.gaps
    engine.dispose()
