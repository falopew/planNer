"""Load is occupied waking time, not a productivity measure."""

from dataclasses import dataclass
from datetime import date, datetime
from statistics import fmean

from src.models.free_gap import FreeGap

MODERATE, BUSY, VERY_BUSY = 50, 75, 85


@dataclass(frozen=True)
class DayLoad:
    day: date
    awake_minutes: float
    occupied_minutes: float
    free_minutes: float

    @property
    def load_percent(self) -> float:
        return 100 * self.occupied_minutes / self.awake_minutes

    @property
    def label(self) -> str:
        if self.load_percent >= VERY_BUSY:
            return "Very busy"
        if self.load_percent >= BUSY:
            return "Busy"
        return "Moderate" if self.load_percent >= MODERATE else "Light"


def day_load(wake: datetime, bedtime: datetime, gaps: list[FreeGap]) -> DayLoad:
    """Reuse the complement of merged busy intervals; no second union or cap."""
    awake = (bedtime - wake).total_seconds() / 60
    if awake <= 0:
        raise ValueError("The waking interval must have a positive duration.")
    free = sum(gap.duration_minutes for gap in gaps)
    return DayLoad(wake.date(), awake, awake - free, free)


@dataclass(frozen=True)
class LoadSummary:
    days: list[DayLoad]
    average: float
    busiest: DayLoad
    lightest: DayLoad


def summarize_load(days: list[DayLoad]) -> LoadSummary:
    """Chronological input: first day wins a tie."""
    return LoadSummary(
        days,
        fmean(d.load_percent for d in days),
        max(days, key=lambda d: d.load_percent),
        min(days, key=lambda d: d.load_percent),
    )
