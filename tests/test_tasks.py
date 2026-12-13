from dataclasses import replace
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from src.database import db
from src.database.models import BlockRecord
from src.database.task_repository import TaskRepository
from src.models.task import TaskInput
from src.services.task_service import TaskService, validate_task

DUE = datetime(2027, 1, 14, 18)
INPUT = TaskInput(title=" Report ", deadline=DUE, estimated_minutes=180)


@pytest.mark.parametrize(
    "changes",
    [
        {"title": " "},
        {"deadline": None},
        {"deadline": DUE.replace(tzinfo=UTC)},
        {"estimated_minutes": 0},
        {"estimated_minutes": 50000},
        {"priority": "urgent"},
        {"can_split": True, "minimum_block_minutes": 0},
        {"can_split": True, "minimum_block_minutes": 181},
    ],
)
def test_invalid_task(changes: dict) -> None:
    with pytest.raises(ValueError):
        validate_task(replace(INPUT, **changes))


def test_task_crud_restart_and_states(tmp_path: Path) -> None:
    path = tmp_path / "tasks.db"
    engine = db.initialize_database(path)
    service = TaskService(TaskRepository(engine))
    task = service.create(INPUT)
    assert task.status == "pending" and not task.blocks and task.title == "Report"
    assert task.minimum_block_minutes == 180
    edited = service.update(
        task.id, replace(INPUT, title="Final", can_split=True, minimum_block_minutes=45)
    )
    engine.dispose()
    engine = db.initialize_database(path)
    service = TaskService(TaskRepository(engine))
    assert service.get(task.id) == edited
    assert service.set_status(task.id, "completed", DUE).completed_at == DUE
    with pytest.raises(ValueError):
        service.update(task.id, INPUT)
    assert not service.list_tasks("Active")
    assert service.set_status(task.id, "pending", DUE).completed_at is None
    assert service.set_status(task.id, "cancelled", DUE).status == "cancelled"
    assert service.delete(task.id) and not service.get(task.id)
    engine.dispose()


def test_block_relationship_and_cascade(tmp_path: Path) -> None:
    engine = db.initialize_database(tmp_path / "task.db")
    repo = TaskRepository(engine)
    task = TaskService(repo).create(INPUT)
    with repo.write() as session:
        session.add(
            BlockRecord(
                task_id=task.id,
                start_datetime=DUE - timedelta(hours=3),
                end_datetime=DUE,
                created_at=DUE,
            )
        )
    assert repo.get(task.id).scheduled_minutes == 180
    assert repo.delete(task.id)
    with engine.connect() as conn:
        assert conn.exec_driver_sql("SELECT count(*) FROM task_blocks").scalar() == 0
    engine.dispose()


def test_task_ui(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    init = db.initialize_database
    monkeypatch.setattr(db, "initialize_database", lambda: init(tmp_path / "ui.db"))
    app = AppTest.from_file(
        str(Path(__file__).parents[1] / "app.py"), default_timeout=15
    ).run()
    app.radio(key="page").set_value("Tasks").run()
    assert any("No tasks" in x.value for x in app.info)
    app.text_input[0].set_value("Draft")
    next(b for b in app.button if b.label == "Create task").click().run()
    app.button(key="edit_task_1").click().run()
    app.text_input[0].set_value("Final")
    next(b for b in app.button if b.label == "Save task").click().run()
    assert "Final" in [s.value for s in app.subheader]
    app.button(key="delete_task_1").click().run()
    app.button(key="keep_1").click().run()
    app.button(key="complete_1").click().run()
    next(r for r in app.radio if r.label == "Show").set_value("Completed").run()
    assert "Final" in [s.value for s in app.subheader]
    app.button(key="delete_task_1").click().run()
    app.button(key="confirm_task_1").click().run()
    assert not app.exception and "Final" not in [s.value for s in app.subheader]
