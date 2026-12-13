"""Task validation and explicit user actions. No automatic calendar writes."""

from dataclasses import asdict, replace
from datetime import datetime

from sqlalchemy.orm import Session

from src.database.models import TaskRecord
from src.database.task_repository import TaskRepository, to_task, touch
from src.models.task import CLOSED, MAX_ESTIMATE, PRIORITIES, FlexibleTask, TaskInput
from src.services.validation import (
    InputValidationError,
    normalize_text,
    validate_local_datetime,
    validate_title,
)


def validate_task(data: TaskInput) -> TaskInput:
    title = validate_title(data.title)
    validate_local_datetime(data.deadline, "Deadline")
    total = data.estimated_minutes
    if type(total) is not int or not 0 < total <= MAX_ESTIMATE:
        raise InputValidationError(f"Estimate must be 1 to {MAX_ESTIMATE:,} minutes.")
    if data.priority not in PRIORITIES or type(data.can_split) is not bool:
        raise InputValidationError("Choose a priority and splitting option.")
    minimum = data.minimum_block_minutes if data.can_split else total
    if type(minimum) is not int or not 0 < minimum <= total:
        raise InputValidationError("Minimum block must be between 1 and the estimate.")
    return replace(
        data,
        title=title,
        category=normalize_text(data.category, "Category") or "Other",
        description=normalize_text(data.description, "Description"),
        minimum_block_minutes=minimum,
    )


def require_task(session: Session, task_id: int) -> TaskRecord:
    row = session.get(TaskRecord, task_id)
    if row is None:
        raise InputValidationError("That task no longer exists.")
    return row


def active_status(task: FlexibleTask) -> str:
    if not task.blocks:
        return "pending"
    return "scheduled" if task.remaining_minutes == 0 else "partially_scheduled"


class TaskService:
    def __init__(self, repository: TaskRepository) -> None:
        self.repository = repository

    def create(self, data: TaskInput) -> FlexibleTask:
        return self.repository.create(validate_task(data), datetime.now())

    def get(self, task_id: int) -> FlexibleTask | None:
        return self.repository.get(task_id)

    def list_tasks(self, view: str = "All") -> list[FlexibleTask]:
        tasks = self.repository.list_tasks()
        if view == "Active":
            tasks = [t for t in tasks if t.status not in CLOSED]
        elif view != "All":
            tasks = [t for t in tasks if t.status == view.lower()]
        return sorted(
            tasks, key=lambda t: (t.deadline, -PRIORITIES.index(t.priority), t.id)
        )

    def update(self, task_id: int, data: TaskInput) -> FlexibleTask:
        data = validate_task(data)
        with self.repository.write() as session:
            row = require_task(session, task_id)
            if row.status in CLOSED:
                raise InputValidationError("Restore this task before editing.")
            fields = (
                "deadline",
                "estimated_minutes",
                "can_split",
                "minimum_block_minutes",
            )
            if row.blocks and any(getattr(row, k) != getattr(data, k) for k in fields):
                raise InputValidationError(
                    "Tasks with blocks keep their timing settings."
                )
            for k, v in asdict(data).items():
                setattr(row, k, v)
            touch(row, datetime.now())
            return to_task(row)

    def set_status(self, task_id: int, status: str, now: datetime) -> FlexibleTask:
        validate_local_datetime(now, "Current time")
        with self.repository.write() as session:
            row = require_task(session, task_id)
            if status == "pending" and row.status in CLOSED:
                row.status = active_status(to_task(row))
            elif status in CLOSED and row.status not in CLOSED:
                row.blocks[:] = [b for b in row.blocks if b.start_datetime < now]
                row.status = status
            else:
                raise InputValidationError("That task status has already changed.")
            row.completed_at = now if row.status == "completed" else None
            touch(row, now)
            return to_task(row)

    def delete(self, task_id: int) -> bool:
        return self.repository.delete(task_id)
