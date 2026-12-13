from dataclasses import replace
from datetime import datetime, timedelta

import pytest

from src.engine.scheduler import Slot, candidate_slots, score, suggest
from src.models.preferences import Preferences
from src.models.task import FlexibleTask

NOW = datetime(2026, 12, 14, 8)
TASK = FlexibleTask(
    id=1,
    title="Essay",
    deadline=NOW + timedelta(days=2),
    estimated_minutes=120,
    priority="medium",
    created_at=NOW,
    updated_at=NOW,
    status="pending",
)


def at(minutes: int) -> datetime:
    return NOW + timedelta(minutes=minutes)


def test_whole_fit_alignment_and_deadline() -> None:
    task = replace(TASK, deadline=at(130))
    slots = [Slot(at(5), at(180), 0)]
    plan = suggest(task, NOW, 7, slots)
    assert len(plan.blocks) == 1 and plan.blocks[0].start == at(5)
    assert plan.blocks[0].end <= task.deadline
    assert suggest(TASK, NOW, 7, slots).blocks[0].start == at(15)
    assert not suggest(replace(task, deadline=at(119)), NOW, 7, slots).blocks
    assert not suggest(task, at(20), 7, slots).blocks
    assert not suggest(task, at(130), 7, slots).blocks


def test_horizon_no_past_or_sleep() -> None:
    now = NOW + timedelta(seconds=1)
    slots = candidate_slots(now, 7, Preferences(), [])
    assert slots[0].start == at(1)
    assert all(now <= s.start < s.end <= now + timedelta(days=7) for s in slots)
    assert slots[0].end == at(16 * 60)
    with pytest.raises(ValueError):
        candidate_slots(now, 365, Preferences(), [])


def test_split_balances_small_tail_and_no_partial_non_split() -> None:
    slots = [Slot(NOW, at(100), 0), Slot(at(150), at(210), 0)]
    assert not suggest(TASK, NOW, 7, slots).blocks
    split = replace(TASK, can_split=True, minimum_block_minutes=45)
    result = suggest(split, NOW, 7, slots)
    assert result == suggest(split, NOW, 7, slots)
    assert [(b.end - b.start).total_seconds() / 60 for b in result.blocks] == [75, 45]
    assert not suggest(replace(split, minimum_block_minutes=65), NOW, 7, slots).blocks


def test_normalized_score_and_day_preference() -> None:
    a = Slot(NOW, at(120), 0.5)
    b = Slot(at(1440), at(1560), 0.1)
    assert suggest(TASK, NOW, 7, [a, b]).blocks[0].start == b.start
    base = score(TASK, NOW, a, 120)
    assert base == pytest.approx(0.4 / 3 + 0.3 * 0.5 + 0.2 + 0.1 * 0.5)
    for task in [replace(TASK, priority="high"), replace(TASK, deadline=at(150))]:
        assert base < score(task, NOW, a, 120) <= 1
    assert base > score(TASK, NOW, replace(a, end=at(240)), 120)
