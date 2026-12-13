from datetime import date, timedelta

from src.engine.insights import Report, analyze
from src.services.schedule_service import ScheduleService
from src.services.task_service import TaskService
from src.utils.time_utils import get_day_bounds

PERIODS = (7, 30)


def get_insights(
    schedule: ScheduleService, tasks: TaskService, today: date, count: int
) -> Report:
    if count not in PERIODS:
        raise ValueError("Choose the last 7 or 30 days.")
    first = today - timedelta(days=count - 1)
    items = schedule.planning_snapshot(first, count)
    relevant = tasks.repository.for_report(
        get_day_bounds(first)[0], get_day_bounds(today)[1]
    )
    return analyze(first, count, schedule.preferences, items, relevant)
