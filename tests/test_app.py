"""Smoke-test the Streamlit screen without touching the user's database."""

from pathlib import Path

from pytest import MonkeyPatch
from streamlit.testing.v1 import AppTest

from src.database import db


def test_app_healthy_reruns_without_technical_banner(
    tmp_path: Path, monkeypatch: MonkeyPatch
) -> None:
    initialize = db.initialize_database
    monkeypatch.setattr(
        db, "initialize_database", lambda: initialize(tmp_path / "planlayer.db")
    )
    app_path = Path(__file__).resolve().parents[1] / "app.py"
    app = AppTest.from_file(str(app_path), default_timeout=15).run()
    assert not app.exception
    assert app.title[0].value == "PlanLayer"
    assert not app.error and not app.success
    assert list(app.radio(key="page").options) == [
        "Today",
        "Calendar",
        "Tasks",
        "Insights",
        "Settings",
    ]
    app.run()
    assert not app.exception
    assert not app.error and not app.success
    assert all("Milestone" not in c.value for c in app.caption)


def test_app_reports_initialization_failure(monkeypatch: MonkeyPatch) -> None:
    def fail() -> None:
        raise PermissionError("Test-only failure")

    monkeypatch.setattr(db, "initialize_database", fail)
    app_path = Path(__file__).resolve().parents[1] / "app.py"
    app = AppTest.from_file(str(app_path), default_timeout=15).run()
    assert not app.exception
    assert "Database unavailable" in app.error[0].value


def test_failed_health_check(tmp_path: Path, monkeypatch: MonkeyPatch) -> None:
    init = db.initialize_database
    monkeypatch.setattr(db, "initialize_database", lambda: init(tmp_path / "test.db"))
    monkeypatch.setattr(db, "check_database_health", lambda engine: False)
    app = AppTest.from_file(
        str(Path(__file__).parents[1] / "app.py"), default_timeout=15
    ).run()
    assert not app.exception and "connection check failed" in app.error[0].value
    assert not app.success and not app.metric
