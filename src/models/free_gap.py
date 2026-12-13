from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True, order=True)
class FreeGap:
    start_datetime: datetime
    end_datetime: datetime

    @property
    def duration_minutes(self) -> float:
        return (self.end_datetime - self.start_datetime).total_seconds() / 60
