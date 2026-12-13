import sqlite3
from datetime import UTC, date, datetime, time
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from src.database import db
from src.database.preferences_repository import PreferencesRepository
from src.engine.planning_day import awake_window, validate_preferences
from src.models.preferences import Preferences
from src.services.preferences_service import PreferencesService


def test_m5_snapshot_and_profile_survive_restarts(tmp_path: Path) -> None:
    path = tmp_path / "old.db"
    with sqlite3.connect(path) as connection:
        connection.executescript(
            (Path(__file__).parent / "fixtures/m5.sql").read_text()
        )
        before = [
            connection.execute(f"SELECT * FROM {table}").fetchall()
            for table in ("events", "reminders")
        ]
    edited = Preferences(preferred_wake_time=time(10), morning_preparation_minutes=0)
    for startup in range(3):
        engine = db.initialize_database(path)
        service = PreferencesService(PreferencesRepository(engine))
        assert service.get() == (edited if startup else Preferences())
        if not startup:
            service.save(edited)
            with pytest.raises(ValueError):
                service.save(Preferences(default_commute_minutes=-1))
        engine.dispose()
        with sqlite3.connect(path) as connection:
            assert [
                connection.execute(f"SELECT * FROM {table}").fetchall()
                for table in ("events", "reminders")
            ] == before
            assert connection.execute(
                "SELECT count(*) FROM user_preferences"
            ).fetchone() == (1,)


@pytest.mark.parametrize(
    "params",
    [
        {"preferred_sleep_minutes": 0},
        {"preferred_sleep_minutes": 1440},
        {"preferred_wake_time": time(8, tzinfo=UTC)},
        {"morning_preparation_minutes": -1},
        {"lunch_window_end": time(10)},
        {"dinner_window_start": time(21)},
        {"lunch_duration_minutes": 121},
        {"dinner_duration_minutes": 0},
    ],
)
def test_invalid_preferences(params: dict) -> None:
    with pytest.raises(ValueError):
        validate_preferences(Preferences(**params))


@pytest.mark.parametrize("hour,end_hour", [(8, 0), (10, 2)])
def test_planning_day(hour: int, end_hour: int) -> None:
    assert awake_window(
        date(2026, 12, 31), Preferences(preferred_wake_time=time(hour))
    ) == (datetime(2026, 12, 31, hour), datetime(2027, 1, 1, end_hour))


def test_settings_form(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    init = db.initialize_database
    monkeypatch.setattr(db, "initialize_database", lambda: init(tmp_path / "ui.db"))
    app = AppTest.from_file(
        str(Path(__file__).parents[1] / "app.py"), default_timeout=15
    ).run()
    app.radio(key="page").set_value("Settings").run()
    app.time_input[0].set_value(time(7))
    next(b for b in app.button if b.label == "Save preferences").click().run()
    assert not app.exception and not app.error
    engine = db.initialize_database()
    assert PreferencesRepository(engine).get().preferred_wake_time == time(7)
    engine.dispose()
