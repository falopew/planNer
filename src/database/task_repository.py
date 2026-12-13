"""Task and block persistence, with a single writer for multi-step updates."""

from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import asdict, fields
from datetime import datetime, timedelta

from sqlalchemy import Engine, select, text
from sqlalchemy.orm import Session

from src.database.models import BlockRecord, TaskRecord
from src.models.task import FlexibleTask, TaskBlock, TaskInput


def to_block(row: BlockRecord, title: str, category: str) -> TaskBlock:
    return TaskBlock(
        id=row.id,
        task_id=row.task_id,
        title=title,
        category=category,
        start_datetime=row.start_datetime,
        end_datetime=row.end_datetime,
        created_at=row.created_at,
    )


def to_task(row: TaskRecord) -> FlexibleTask:
    return FlexibleTask(
        **{f.name: getattr(row, f.name) for f in fields(TaskInput)},
        id=row.id,
        status=row.status,
        created_at=row.created_at,
        updated_at=row.updated_at,
        completed_at=row.completed_at,
        blocks=tuple(to_block(b, row.title, row.category) for b in row.blocks),
    )


def touch(row: TaskRecord, now: datetime) -> None:
    row.updated_at = max(now, row.updated_at + timedelta(microseconds=1))


class TaskRepository:
    def __init__(self, engine: Engine) -> None:
        self.engine = engine

    @contextmanager
    def write(self) -> Iterator[Session]:
        with Session(self.engine) as session, session.begin():
            session.execute(text("BEGIN IMMEDIATE"))
            yield session

    def create(self, data: TaskInput, now: datetime) -> FlexibleTask:
        with self.write() as session:
            row = TaskRecord(**asdict(data), created_at=now, updated_at=now)
            session.add(row)
            session.flush()
            return to_task(row)

    def get(self, task_id: int) -> FlexibleTask | None:
        with Session(self.engine) as session:
            row = session.get(TaskRecord, task_id)
            return to_task(row) if row else None

    def list_tasks(self) -> list[FlexibleTask]:
        with Session(self.engine) as session:
            rows = session.scalars(
                select(TaskRecord).order_by(TaskRecord.deadline, TaskRecord.id)
            )
            return [to_task(row) for row in rows]

    def for_report(self, start: datetime, end: datetime) -> list[FlexibleTask]:
        with Session(self.engine) as session:
            rows = session.scalars(
                select(TaskRecord).where(
                    ((TaskRecord.deadline >= start) & (TaskRecord.deadline < end))
                    | (
                        (TaskRecord.completed_at >= start)
                        & (TaskRecord.completed_at < end)
                    )
                )
            )
            return [to_task(row) for row in rows]

    def delete(self, task_id: int) -> bool:
        with self.write() as session:
            row = session.get(TaskRecord, task_id)
            if row is None:
                return False
            session.delete(row)
            return True

    def blocks_between(self, start: datetime, end: datetime) -> list[TaskBlock]:
        with Session(self.engine) as session:
            rows = session.execute(
                select(BlockRecord, TaskRecord.title, TaskRecord.category)
                .join(TaskRecord)
                .where(
                    BlockRecord.start_datetime < end, BlockRecord.end_datetime > start
                )
                .order_by(BlockRecord.start_datetime, BlockRecord.id)
            )
            return [to_block(row, title, category) for row, title, category in rows]
