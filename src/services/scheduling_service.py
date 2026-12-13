"""Preview first. Recheck under SQLite's writer lock before accepting."""

from datetime import datetime, timedelta

from src.database.models import BlockRecord
from src.database.preferences_repository import read_preferences
from src.database.task_repository import TaskRepository, to_task, touch
from src.engine.scheduler import HORIZONS, Proposal, candidate_slots, suggest
from src.models.task import CLOSED, FlexibleTask
from src.services.schedule_service import ScheduleService
from src.services.task_service import active_status, require_task
from src.services.validation import InputValidationError, validate_local_datetime

STALE = "Your schedule changed. Please generate suggestions again."


class SchedulingService:
    def __init__(self, repository: TaskRepository, schedule: ScheduleService) -> None:
        self.repository = repository
        self.schedule = schedule.with_blocks(repository)

    def propose(
        self, tasks: list[FlexibleTask], now: datetime, horizon: int
    ) -> Proposal:
        """Rank feasible tasks in one snapshot. The user accepts one plan at a time."""
        validate_local_datetime(now, "Current time")
        if horizon not in HORIZONS or not tasks:
            raise InputValidationError("Choose a task and a planning horizon.")
        first = now.date() - timedelta(days=1)
        snapshot = self.schedule.planning_snapshot(first, horizon + 2)
        slots = candidate_slots(now, horizon, self.schedule.preferences, snapshot)
        proposals = [suggest(task, now, horizon, slots) for task in tasks]
        return min(
            proposals,
            key=lambda p: (not p.blocks, -p.score, p.task.deadline, p.task.id),
        )

    def accept(self, proposal: Proposal, now: datetime) -> FlexibleTask:
        validate_local_datetime(now, "Current time")
        if not proposal.blocks or any(b.start < now for b in proposal.blocks):
            raise InputValidationError(STALE)
        with self.repository.write() as session:
            row = require_task(session, proposal.task.id)
            current = to_task(row)
            if (
                current != proposal.task
                or read_preferences(session) != self.schedule.preferences
            ):
                raise InputValidationError(STALE)
            # BEGIN IMMEDIATE prevents a second writer between these reads
            # and the insert. Use the original scoring instant for reproducibility.
            fresh = self.propose([current], proposal.generated_at, proposal.horizon)
            if fresh != proposal:
                raise InputValidationError(STALE)
            for block in fresh.blocks:
                row.blocks.append(
                    BlockRecord(
                        start_datetime=block.start,
                        end_datetime=block.end,
                        created_at=now,
                    )
                )
            session.flush()
            row.status = active_status(to_task(row))
            touch(row, now)
            return to_task(row)

    def unschedule(self, task_id: int, block_id: int, now: datetime) -> FlexibleTask:
        validate_local_datetime(now, "Current time")
        with self.repository.write() as session:
            row = require_task(session, task_id)
            block = next((b for b in row.blocks if b.id == block_id), None)
            if not block or block.start_datetime < now or row.status in CLOSED:
                raise InputValidationError(
                    "Only future blocks on active tasks can be removed."
                )
            row.blocks.remove(block)
            row.status = active_status(to_task(row))
            touch(row, now)
            return to_task(row)
