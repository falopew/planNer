"""A free interval is calculated, never persisted."""

from dataclasses import dataclass
from datetime import datetime, timedelta


@dataclass(frozen=True)
class FreeGap:
    start: datetime
    end: datetime

    @property
    def duration(self) -> timedelta:
        return self.end - self.start
