from datetime import datetime, timedelta

import pytest

from src.engine.free_gaps import find_free_gaps
from src.engine.load import day_load
from src.engine.recommendations import Recommendation, prepare_day
from src.models.conflict import DayAgenda
from src.models.event import Event
from src.models.preferences import Preferences

BASE = datetime(2026, 12, 14)


def at(hour: int, minute: int = 0) -> datetime:
    return BASE + timedelta(hours=hour, minutes=minute)


def recommendations(
    *events: tuple[int, int], location: str = ""
) -> dict[str, Recommendation]:
    items = [
        Event(
            id=a,
            title="Lecture",
            location=location,
            start_datetime=at(a),
            end_datetime=at(b),
            created_at=BASE,
            updated_at=BASE,
        )
        for a, b in events
    ]
    gaps = find_free_gaps(items, at(8), at(24))
    agenda = DayAgenda(items, [], gaps, day_load(at(8), at(24), gaps))
    return {n.kind: n for n in prepare_day(agenda, Preferences())}


def test_early_event_travel_bed_and_wake() -> None:
    notes = recommendations((8, 10), location="Campus")
    assert notes["wake"].suggested_start == at(6, 45)
    assert notes["bed"].suggested_start == at(-2, 45)
    assert notes["leave"].suggested_start == at(7, 30)


@pytest.mark.parametrize("hour,wake", [(8, at(7, 15)), (12, at(8))])
def test_no_location_or_late_start(hour: int, wake: datetime) -> None:
    notes = recommendations((hour, 14))
    assert notes["wake"].suggested_start == wake and "leave" not in notes


def test_meals_and_longest() -> None:
    notes = recommendations((10, 13), (18, 19))
    assert notes["lunch"].suggested_start == at(13)
    assert notes["lunch"].suggested_end == at(13, 45)
    assert notes["dinner"].suggested_start == at(19)
    assert notes["longest"].suggested_start == at(13)
    assert notes["longest"].suggested_end == at(18)


def test_conflicts_full_day_and_no_meal() -> None:
    notes = recommendations((8, 23), (12, 24))
    assert notes["busy"].priority == "high"
    assert "longest" not in notes
    for meal in ["lunch", "dinner"]:
        assert notes[meal].suggested_start is None
        assert "No free" in notes[meal].explanation


def test_empty_tomorrow() -> None:
    notes = recommendations()
    assert "first" not in notes and "busy" not in notes
    assert notes["wake"].suggested_start == at(8)
    assert notes["longest"].suggested_start == at(8)
    assert notes["lunch"].suggested_start == at(12, 37)
