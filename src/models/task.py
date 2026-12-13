"""A deadline describes work; only an accepted block reserves time."""

from dataclasses import dataclass
from datetime import datetime

PRIORITIES = ("low", "medium", "high")
CLOSED = ("completed", "cancelled")
MAX_ESTIMATE = 60 * 24 * 30


@dataclass(frozen=True, kw_only=True)
class TaskInput:
    title: str
    deadline: datetime
    estimated_minutes: int
    description: str = ""
    category: str = "Other"
    priority: str = "medium"
    can_split: bool = False
    minimum_block_minutes: int = 1


@dataclass(frozen=True, kw_only=True)
class TaskBlock:
    id: int
    task_id: int
    title: str
    category: str
    start_datetime: datetime
    end_datetime: datetime
    created_at: datetime

    @property
    def minutes(self) -> int:
        return int((self.end_datetime - self.start_datetime).total_seconds() // 60)


@dataclass(frozen=True, kw_only=True)
class FlexibleTask(TaskInput):
    id: int
    status: str
    created_at: datetime
    updated_at: datetime
    completed_at: datetime | None = None
    blocks: tuple[TaskBlock, ...] = ()

    @property
    def scheduled_minutes(self) -> int:
        return sum(block.minutes for block in self.blocks)

    @property
    def remaining_minutes(self) -> int:
        return self.estimated_minutes - self.scheduled_minutes
