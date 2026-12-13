"""A complete planning week, backed by a real temporary SQLite file."""

import sqlite3
from datetime import datetime, timedelta
from pathlib import Path

from pytest import MonkeyPatch
from streamlit.testing.v1 import AppTest

from src.database import db
from src.database.preferences_repository import PreferencesRepository
from src.database.reminder_repository import ReminderRepository
from src.database.repositories import EventRepository
from src.database.task_repository import TaskRepository
from src.models.event import EventInput
from src.models.preferences import Preferences
from src.models.reminder import ReminderInput
from src.models.task import TaskBlock, TaskInput
from src.services.event_service import EventService
from src.services.insights_service import get_insights
from src.services.reminder_service import ReminderService
from src.services.schedule_service import ScheduleService
from src.services.scheduling_service import SchedulingService
from src.services.task_service import TaskService
from src.ui import calendar


def test_v1_week(tmp_path: Path, monkeypatch: MonkeyPatch) -> None:
    path = tmp_path / "portfolio.db"
    init = db.initialize_database
    monkeypatch.setattr(db, "initialize_database", lambda: init(path))
    engine = db.initialize_database()
    monday = datetime(2026, 12, 14)
    wed = monday + timedelta(days=2)
    friday = monday + timedelta(days=4)
    now = wed.replace(hour=8)
    p = PreferencesRepository(engine).get()
    assert p == Preferences()
    events = EventService(EventRepository(engine))
    reminders = ReminderService(ReminderRepository(engine))
    tasks = TaskService(TaskRepository(engine))
    schedule = ScheduleService(events, reminders, p, tasks.repository)
    planner = SchedulingService(tasks.repository, schedule)
    events.create_event(
        EventInput(
            title="University",
            category="Study",
            location="Campus",
            start_datetime=monday.replace(hour=10),
            end_datetime=monday.replace(hour=12),
            recurrence_rule="FREQ=WEEKLY;BYDAY=MO,WE",
        )
    )
    events.create_event(
        EventInput(
            title="Sport",
            category="Sport",
            start_datetime=friday.replace(hour=19),
            end_datetime=friday.replace(hour=21),
        )
    )
    events.create_event(
        EventInput(
            title="Extra",
            start_datetime=wed.replace(hour=11),
            end_datetime=wed.replace(hour=13),
        )
    )
    reminders.create_reminder(
        ReminderInput(title="Bell", reminder_datetime=wed.replace(hour=11))
    )
    task = tasks.create(
        TaskInput(
            title="COMP",
            deadline=(wed + timedelta(days=1)).replace(hour=23, minute=59),
            estimated_minutes=180,
            can_split=True,
            minimum_block_minutes=45,
            priority="high",
        )
    )
    before = schedule.get_day_agenda(wed.date())
    assert len(before.conflicts) == 1 and len(before.items) == 3
    assert [g.duration_minutes for g in before.gaps] == [120, 660]
    assert before.load.load_percent == 18.75
    percent, notes = schedule.prepare_tomorrow((wed - timedelta(days=1)).date())
    assert percent == 18.75
    assert next(n for n in notes if n.kind == "leave").suggested_start == wed.replace(
        hour=9, minute=30
    )
    assert next(n for n in notes if n.kind == "lunch").suggested_start == wed.replace(
        hour=13
    )
    preview = planner.propose([task], now, 7)
    assert preview.blocks and all(
        now <= b.start < b.end <= task.deadline for b in preview.blocks
    )
    assert all(
        any(
            g.start_datetime <= b.start < b.end <= g.end_datetime
            for g in schedule.get_day_agenda(b.start.date()).gaps
        )
        for b in preview.blocks
    )
    accepted = planner.accept(preview, now)
    assert accepted.scheduled_minutes == 180
    chosen = preview.blocks[0].start.date()
    baseline = before.load.occupied_minutes if chosen == wed.date() else 0
    after = schedule.get_day_agenda(chosen)
    assert any(isinstance(item, TaskBlock) for item in after.items)
    assert after.load.occupied_minutes == baseline + 180
    assert after.load.free_minutes == 960 - baseline - 180
    assert get_insights(schedule, tasks, friday.date(), 7).task_minutes == 180
    engine.dispose()

    engine = db.initialize_database()
    tasks = TaskService(TaskRepository(engine))
    assert tasks.get(task.id) == accepted
    assert len(EventRepository(engine).list_events()) == 3
    assert len(ReminderRepository(engine).list_reminders()) == 1
    monkeypatch.setattr(calendar, "local_today", lambda: wed.date())
    with sqlite3.connect(path) as connection:
        saved_rows = list(connection.iterdump())
    app = AppTest.from_file(
        str(Path(__file__).parents[1] / "app.py"), default_timeout=15
    ).run()
    assert any("1 event conflict" in x.value for x in app.warning)
    for page in ["Calendar", "Insights", "Today"]:
        app.radio(key="page").set_value(page).run()
        assert not app.exception and not app.error
    with sqlite3.connect(path) as connection:
        assert list(connection.iterdump()) == saved_rows
    assert tasks.get(task.id) == accepted
    done = tasks.set_status(task.id, "completed", now)
    assert not done.blocks and done.status == "completed"
    engine.dispose()
    engine = db.initialize_database()
    assert TaskRepository(engine).get(task.id) == done
    engine.dispose()
