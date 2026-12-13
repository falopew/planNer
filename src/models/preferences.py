"""One local planning profile; defaults live here, not in the UI."""

from dataclasses import dataclass
from datetime import time


@dataclass(frozen=True, kw_only=True)
class Preferences:
    preferred_wake_time: time = time(8)
    preferred_sleep_minutes: int = 480
    morning_preparation_minutes: int = 45
    default_commute_minutes: int = 30
    lunch_window_start: time = time(12)
    lunch_window_end: time = time(14)
    lunch_duration_minutes: int = 45
    dinner_window_start: time = time(18)
    dinner_window_end: time = time(21)
    dinner_duration_minutes: int = 60
