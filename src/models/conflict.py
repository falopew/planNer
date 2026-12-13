"""Read-only conflict results; never database records."""

from dataclasses import dataclass
from datetime import date, datetime

from src.engine.load import DayLoad, LoadSummary
from src.models.free_gap import FreeGap
from src.models.items import CalendarItem, Occupant


@dataclass(frozen=True)
class EventConflict:
    first: Occupant
    second: Occupant
    overlap_start: datetime
    overlap_end: datetime


@dataclass(frozen=True)
class DayAgenda:
    items: list[CalendarItem]
    conflicts: list[EventConflict]
    gaps: list[FreeGap]
    load: DayLoad


@dataclass(frozen=True)
class WeekAgenda:
    days: dict[date, list[CalendarItem]]
    conflicts: list[EventConflict]
    gaps: dict[date, list[FreeGap]]
    load: LoadSummary
