"""Deterministic greedy scheduling. These objects are previews, never saved rows."""

from dataclasses import dataclass
from datetime import datetime, timedelta

from src.engine.free_gaps import find_free_gaps
from src.engine.load import day_load
from src.engine.planning_day import awake_window
from src.models.items import CalendarItem
from src.models.preferences import Preferences
from src.models.task import CLOSED, FlexibleTask

HORIZONS = (7, 14, 30)
GRID_MINUTES = 15
PRIORITY = {"low": 0.0, "medium": 0.5, "high": 1.0}
NO_FIT = "No feasible block was found before the deadline."


@dataclass(frozen=True)
class Slot:
    start: datetime
    end: datetime
    load: float

    @property
    def minutes(self) -> int:
        return int((self.end - self.start).total_seconds() // 60)


@dataclass(frozen=True)
class SuggestedBlock:
    start: datetime
    end: datetime
    score: float
    load: float


@dataclass(frozen=True)
class Proposal:
    task: FlexibleTask
    blocks: tuple[SuggestedBlock, ...]
    generated_at: datetime
    horizon: int
    explanation: str

    @property
    def score(self) -> float:
        return (
            sum(b.score for b in self.blocks) / len(self.blocks) if self.blocks else 0
        )


def candidate_slots(
    now: datetime, horizon: int, preferences: Preferences, items: list[CalendarItem]
) -> list[Slot]:
    if now.tzinfo is not None or horizon not in HORIZONS:
        raise ValueError("Choose a local time and a 7, 14 or 30 day horizon.")
    limit = now + timedelta(days=horizon)
    slots = []
    # Yesterday's awake window may still include the early hours of today.
    for offset in range(-1, horizon + 1):
        wake, bed = awake_window(now.date() + timedelta(days=offset), preferences)
        if bed <= now or wake >= limit:
            continue
        gaps = find_free_gaps(items, wake, bed)
        load = day_load(wake, bed, gaps).load_percent / 100
        for gap in gaps:
            start = max(now, gap.start_datetime)
            end = min(limit, gap.end_datetime)
            if start.second or start.microsecond:
                start = start.replace(second=0, microsecond=0) + timedelta(minutes=1)
            if start < end:
                slots.append(Slot(start, end, load))
    return slots


def score(task: FlexibleTask, now: datetime, slot: Slot, minutes: int) -> float:
    days = max(0, (task.deadline - now).total_seconds() / 86400)
    urgency = 1 / (1 + days)
    quality = minutes / slot.minutes
    return (
        0.40 * urgency
        + 0.30 * PRIORITY[task.priority]
        + 0.20 * quality
        + 0.10 * (1 - slot.load)
    )


def _block(
    task: FlexibleTask, now: datetime, slot: Slot, minutes: int
) -> SuggestedBlock:
    aligned = slot.start + timedelta(minutes=(-slot.start.minute) % GRID_MINUTES)
    length = timedelta(minutes=minutes)
    start = aligned if aligned + length <= slot.end else slot.start
    return SuggestedBlock(
        start, start + length, score(task, now, slot, minutes), slot.load
    )


def _allocate(
    task: FlexibleTask, now: datetime, slots: list[Slot]
) -> list[SuggestedBlock]:
    remaining = task.remaining_minutes
    minimum = task.minimum_block_minutes if task.can_split else remaining
    usable = [s for s in slots if s.minutes >= minimum]
    whole = [_block(task, now, s, remaining) for s in usable if s.minutes >= remaining]
    if whole:
        return [min(whole, key=lambda b: (-b.score, b.start))]
    if not task.can_split:
        return []
    # Largest gaps first minimize fragmentation. Reserve the minimum for
    # every later session before filling this one, so no tiny tail is left.
    chosen = []
    capacity = 0
    for slot in sorted(usable, key=lambda s: (-s.minutes, s.load, s.start)):
        chosen.append(slot)
        capacity += slot.minutes
        if capacity >= remaining:
            break
    if capacity < remaining or len(chosen) * minimum > remaining:
        return []
    blocks = []
    for index, slot in enumerate(chosen):
        reserve = (len(chosen) - index - 1) * minimum
        minutes = min(slot.minutes, remaining - reserve)
        blocks.append(_block(task, now, slot, minutes))
        remaining -= minutes
    return sorted(blocks, key=lambda b: b.start)


def suggest(
    task: FlexibleTask, now: datetime, horizon: int, slots: list[Slot]
) -> Proposal:
    if task.status in CLOSED or task.remaining_minutes <= 0:
        return Proposal(task, (), now, horizon, "No work remains to schedule.")
    if task.deadline <= now:
        return Proposal(task, (), now, horizon, "The deadline has passed.")
    end = min(task.deadline, now + timedelta(days=horizon))
    available = [
        Slot(max(s.start, now), min(end, s.end), s.load)
        for s in slots
        if s.start < end and s.end > now
    ]
    blocks = _allocate(task, now, available)
    if not blocks:
        return Proposal(task, (), now, horizon, NO_FIT)
    noun = "block" if len(blocks) == 1 else "blocks"
    explanation = (
        f"{task.priority.title()} priority · due {task.deadline:%a %d %b %H:%M}. "
        f"Fits in {len(blocks)} free {noun}. "
        "Closer deadlines, higher priority, tighter fits and lighter days rank higher."
    )
    return Proposal(task, tuple(blocks), now, horizon, explanation)
