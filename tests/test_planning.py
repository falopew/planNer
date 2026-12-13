from collections.abc import Iterator
from datetime import datetime, timedelta
from pathlib import Path

import pytest
from sqlalchemy import event as sql_event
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

NOW = datetime(2026, 12, 14, 8)
DAY = NOW.date()
DUE = NOW.replace(hour=18)


@pytest.fixture
def setup(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[tuple]:
    init = db.initialize_database
    monkeypatch.setattr(db, "initialize_database", lambda: init(tmp_path / "plan.db"))
    engine = db.initialize_database()
    events = EventService(EventRepository(engine))
    reminders = ReminderService(ReminderRepository(engine))
    tasks = TaskService(TaskRepository(engine))
    schedule = ScheduleService(events, reminders, tasks=tasks.repository)
    yield (
        events,
        reminders,
        tasks,
        schedule,
        SchedulingService(tasks.repository, schedule),
    )
    engine.dispose()


def work(minutes: int = 120, **kwargs: object) -> TaskInput:
    return TaskInput(title="Report", deadline=DUE, estimated_minutes=minutes, **kwargs)


def event(start: int, end: int) -> EventInput:
    return EventInput(
        title="Class",
        start_datetime=NOW.replace(hour=start) - timedelta(days=1),
        end_datetime=NOW.replace(hour=end) - timedelta(days=1),
        recurrence_rule="FREQ=DAILY",
    )


def test_confirm_recurrence_load_recommendations_and_collisions(setup: tuple) -> None:
    events, reminders, tasks, schedule, planner = setup
    events.create_event(event(8, 11))
    events.create_event(event(10, 12))
    reminders.create_reminder(
        ReminderInput(title="Bell", reminder_datetime=NOW.replace(hour=13))
    )
    task = tasks.create(work())
    before = schedule.get_day_agenda(DAY)
    preview = planner.propose([task], NOW, 7)
    assert preview.blocks[0].start == NOW.replace(hour=12)
    assert tasks.get(task.id) == task and schedule.get_day_agenda(DAY) == before
    saved = planner.accept(preview, NOW)
    assert saved.scheduled_minutes == 120 and saved.status == "scheduled"
    after = schedule.get_day_agenda(DAY)
    assert after.load.occupied_minutes == before.load.occupied_minutes + 120 == 360
    assert after.load.free_minutes == before.load.free_minutes - 120
    assert any(isinstance(i, TaskBlock) for i in after.items)
    assert schedule.get_week_agenda(DAY).load.days[0] == after.load
    notes = schedule.prepare_tomorrow(DAY - timedelta(days=1))[1]
    assert next(n for n in notes if n.kind == "lunch").suggested_start is None
    another = tasks.create(work())
    assert planner.propose([another], NOW, 7).blocks[0].start == NOW.replace(hour=14)
    events.create_event(event(12, 14))
    assert len(schedule.get_day_agenda(DAY).conflicts) == 2
    with pytest.raises(ValueError):
        planner.accept(preview, NOW)
    assert len(tasks.get(task.id).blocks) == 1


@pytest.mark.parametrize("cause", ["event", "time", "edit", "block", "preferences"])
def test_stale_atomic(setup: tuple, cause: str) -> None:
    events, _, tasks, _, planner = setup
    task = tasks.create(work())
    plan = planner.propose([task], NOW, 14)
    now = NOW
    if cause == "event":
        events.create_event(event(9, 11))
    elif cause == "edit":
        tasks.update(task.id, work(60))
    elif cause == "time":
        now += timedelta(minutes=1)
    elif cause == "preferences":
        PreferencesRepository(tasks.repository.engine).save(
            Preferences(preferred_sleep_minutes=420)
        )
    else:
        planner.accept(planner.propose([tasks.create(work())], NOW, 14), NOW)
    with pytest.raises(ValueError, match="changed"):
        planner.accept(plan, now)
    assert not tasks.get(task.id).blocks


@pytest.mark.parametrize("status", ["completed", "cancelled"])
def test_split_unschedule_and_history(setup: tuple, status: str) -> None:
    events, _, tasks, _, planner = setup
    events.create_event(event(10, 16))
    task = tasks.create(work(180, can_split=True, minimum_block_minutes=45))
    plan = planner.propose([task], NOW, 7)
    saved = planner.accept(plan, NOW)
    assert len(saved.blocks) == 2
    partial = planner.unschedule(saved.id, saved.blocks[1].id, NOW)
    assert partial.status == "partially_scheduled" and partial.remaining_minutes == 60
    planner.accept(planner.propose([partial], NOW, 7), NOW)
    closed = tasks.set_status(task.id, status, NOW.replace(hour=12))
    assert len(closed.blocks) == 1 and closed.blocks[0].end_datetime.hour == 10
    assert tasks.get(task.id) == closed


def test_suggestion_ui_reject_accept_unschedule(setup: tuple) -> None:
    _, _, tasks, _, _ = setup
    task = tasks.create(
        TaskInput(
            title="Writing",
            deadline=datetime.now() + timedelta(days=3),
            estimated_minutes=60,
        )
    )
    app = AppTest.from_file(
        str(Path(__file__).parents[1] / "app.py"), default_timeout=15
    ).run()
    app.radio(key="page").set_value("Tasks").run()

    def click(label: str) -> None:
        next(b for b in app.button if b.label == label).click().run()
        assert not app.exception and not app.error

    click("Suggest schedule")
    click("Reject")
    assert tasks.get(task.id) == task
    click("Suggest schedule")
    click("Accept schedule")
    block = tasks.get(task.id).blocks[0]
    app.radio(key="page").set_value("Calendar").run()
    app.date_input(key="day_date").set_value(block.start_datetime.date()).run()
    assert any("Scheduled task" in c.value for c in app.caption)
    app.radio(key="page").set_value("Tasks").run()
    click("Unschedule")
    assert tasks.get(task.id).status == "pending"


@pytest.mark.parametrize("count", [7, 30])
def test_insights_recurring_unions_and_bounded_queries(
    setup: tuple, count: int
) -> None:
    events, reminders, tasks, schedule, planner = setup
    assert get_insights(schedule, tasks, DAY, count).empty
    events.create_event(event(10, 12))
    events.create_event(event(11, 13))
    reminders.create_reminder(
        ReminderInput(
            title="Bell",
            reminder_datetime=NOW - timedelta(days=6),
            recurrence_rule="FREQ=DAILY",
        )
    )
    task = tasks.create(work(60, category="Study"))
    scheduled = planner.accept(planner.propose([task], NOW, 7), NOW)
    tasks.set_status(task.id, "completed", scheduled.blocks[0].end_datetime)
    for _ in range(10):
        tasks.create(work())
    before = tasks.list_tasks()
    statements = []

    @sql_event.listens_for(tasks.repository.engine, "before_cursor_execute")
    def capture(conn: object, cursor: object, sql: str, *args: object) -> None:
        statements.append(sql)

    report = get_insights(schedule, tasks, DAY, count)
    assert len(statements) == 7 and all(s.startswith("SELECT") for s in statements)
    assert tasks.list_tasks() == before
    assert len(report.load.days) == count and report.reminders == 7
    assert report.task_minutes == 60 and report.fixed_minutes == 360
    assert report.categories == {"Study": 60, "Other": 360}
    assert report.occupied_minutes == 420 and report.free_minutes == 960 * count - 420
    assert report.completed == report.finished_in_period == 1 and report.active == 10


def test_insights_ui(setup: tuple, monkeypatch: pytest.MonkeyPatch) -> None:
    events, _, _, _, _ = setup
    monkeypatch.setattr(calendar, "local_today", lambda: DAY)
    app = AppTest.from_file(
        str(Path(__file__).parents[1] / "app.py"), default_timeout=15
    ).run()
    app.radio(key="page").set_value("Insights").run()
    assert app.info and not app.get("plotly_chart")
    events.create_event(event(10, 12))
    app.run()
    assert not app.exception and len(app.get("plotly_chart")) == 2
    next(r for r in app.radio if r.label == "Period").set_value(30).run()
    assert not app.exception and app.metric[0].value == "0.8%"


def test_competing_tasks_and_explicit_selection(setup: tuple) -> None:
    _, _, tasks, _, planner = setup
    low = tasks.create(work(priority="low"))
    high = tasks.create(work(priority="high"))
    assert planner.propose([low, high], NOW, 7).task == high
    assert planner.propose([low], NOW, 7).task == low
    assert not tasks.get(high.id).blocks


def test_quick_add_task_and_close(setup: tuple) -> None:
    _, _, tasks, _, _ = setup
    app = AppTest.from_file(
        str(Path(__file__).parents[1] / "app.py"), default_timeout=15
    ).run()
    app.radio(key="page").set_value("Calendar").run()
    app.button(key="quick_add_button").click().run()
    app.radio(key="item_type").set_value("Task").run()
    app.text_input[0].set_value("Essay")
    next(b for b in app.button if b.label == "Create task").click().run()
    assert tasks.list_tasks()[0].title == "Essay"
    next(b for b in app.button if b.label == "Close").click().run()
    assert not app.exception and app.radio(key="page").value == "Calendar"
    assert app.radio(key="calendar_view").value == "Day"
