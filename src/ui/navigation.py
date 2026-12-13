"""Keep the editor separate from the five read-only/navigation destinations."""

import streamlit as st

from src.services.event_service import EventService
from src.services.reminder_service import ReminderService
from src.services.schedule_service import ScheduleService
from src.services.task_service import TaskService
from src.services.validation import InputValidationError
from src.ui.events import render_event_editor
from src.ui.reminders import render_reminder_editor
from src.ui.schedule import render_schedule
from src.ui.tasks import task_form

PAGES = ("Today", "Calendar", "Tasks", "Insights", "Settings")


def _open_editor() -> None:
    if page := st.session_state.page:
        st.session_state.return_page = page
    st.session_state.page = None


def _close_editor() -> None:
    if st.session_state.page is None:
        st.session_state.page = st.session_state.get("return_page", "Today")
    for key in (
        "return_page",
        "editing_event_id",
        "editing_reminder_id",
        "delete_event_id",
        "delete_reminder_id",
    ):
        st.session_state.pop(key, None)


def navigation() -> str:
    st.sidebar.title("PlanLayer")
    page = st.sidebar.radio(
        "Navigate",
        PAGES,
        key="page",
        label_visibility="collapsed",
        on_change=_close_editor,
    )
    st.sidebar.divider()
    st.sidebar.button(
        "Quick add",
        key="quick_add_button",
        type="primary",
        width="stretch",
        on_click=_open_editor,
    )
    st.sidebar.caption(
        "Create an event, reminder or task. Manage saved events and reminders here."
    )
    return page or "Quick add"


def render_editor(
    events: EventService,
    reminders: ReminderService,
    schedule: ScheduleService,
    tasks: TaskService,
) -> None:
    left, right = st.columns([3, 1])
    left.header("Quick add")
    right.button("Close", on_click=_close_editor)
    item_type = st.radio(
        "Add item",
        ("Fixed Event", "Reminder", "Task"),
        horizontal=True,
        key="item_type",
    )
    if item_type == "Task":
        if notice := st.session_state.pop("task_notice", None):
            st.success(notice)
        try:
            task_form(tasks)
        except InputValidationError as error:
            st.error(str(error))
        st.caption("Open Tasks to edit or find time for your work.")
        return
    if item_type == "Fixed Event":
        render_event_editor(events)
    else:
        render_reminder_editor(reminders)
    st.divider()
    render_schedule(schedule)
