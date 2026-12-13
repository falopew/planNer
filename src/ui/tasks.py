"""Task editing and explicit actions."""

from datetime import date, datetime, time, timedelta

import streamlit as st

from src.models.task import CLOSED, PRIORITIES, FlexibleTask, TaskInput
from src.services.task_service import TaskService
from src.services.validation import InputValidationError
from src.ui.categories import CATEGORIES
from src.ui.formatting import duration


def _finish(message: str) -> None:
    for key in ("editing_task", "delete_task", "proposal"):
        st.session_state.pop(key, None)
    st.session_state.task_notice = message
    st.session_state.task_version = st.session_state.get("task_version", 0) + 1
    st.rerun()


def task_form(service: TaskService, task: FlexibleTask | None = None) -> None:
    key = f"task_{task.id if task else 'new'}_{st.session_state.get('task_version', 0)}"
    locked = bool(task and task.blocks)
    if locked:
        st.caption("Timing is fixed while this task has scheduled blocks.")
    with st.form(key):
        title = st.text_input("Task title", task.title if task else "", max_chars=200)
        a, b = st.columns(2)
        day = a.date_input(
            "Due date",
            task.deadline.date() if task else date.today() + timedelta(days=1),
            disabled=locked,
        )
        due = b.time_input(
            "Due time", task.deadline.time() if task else time(23, 59), disabled=locked
        )
        a, b, c = st.columns(3)
        estimate = a.number_input(
            "Estimate (min)",
            min_value=1,
            value=task.estimated_minutes if task else 60,
            disabled=locked,
        )
        priority = b.selectbox(
            "Priority",
            PRIORITIES,
            index=PRIORITIES.index(task.priority) if task else 1,
            format_func=str.title,
        )
        categories = list(CATEGORIES)
        if task and task.category not in categories:
            categories.append(task.category)
        category = c.selectbox(
            "Category",
            categories,
            index=categories.index(task.category if task else "Other"),
        )
        with st.expander("Notes & splitting", expanded=bool(task)):
            description = st.text_area("Notes", task.description if task else "")
            split = st.checkbox(
                "Allow several blocks",
                value=task.can_split if task else False,
                disabled=locked,
            )
            minimum = st.number_input(
                "Minimum when split (min)",
                min_value=1,
                value=task.minimum_block_minutes if task and task.can_split else 30,
                disabled=locked,
            )
        save = st.form_submit_button(
            "Save task" if task else "Create task", type="primary"
        )
        if task and st.form_submit_button("Cancel editing"):
            _finish("Editing cancelled.")
    if save:
        if day is None or due is None:
            st.error("Choose a deadline date and time.")
            return
        data = TaskInput(
            title=title,
            deadline=datetime.combine(day, due),
            estimated_minutes=estimate,
            description=description,
            category=category,
            priority=priority,
            can_split=split,
            minimum_block_minutes=minimum,
        )
        if task:
            service.update(task.id, data)
        else:
            service.create(data)
        _finish("Task saved.")


def _task_actions(service: TaskService, task: FlexibleTask) -> None:
    token = task.id
    if st.session_state.get("delete_task") == token:
        st.warning("Delete this task and all its blocks? This cannot be undone.")
        if st.button("Confirm task deletion", key=f"confirm_task_{token}"):
            service.delete(token)
            _finish("Task deleted.")
        if st.button("Keep task", key=f"keep_{token}"):
            _finish("Task kept.")
        return
    active = task.status not in CLOSED
    actions = st.columns(4 if active else 2)
    if active:
        if actions[0].button("Edit", key=f"edit_task_{token}"):
            st.session_state.editing_task = token
            st.rerun()
        if actions[1].button("Complete", key=f"complete_{token}"):
            service.set_status(token, "completed", datetime.now())
            _finish("Task completed.")
        if actions[2].button("Cancel task", key=f"cancel_task_{token}"):
            service.set_status(token, "cancelled", datetime.now())
            _finish("Task cancelled.")
    elif actions[0].button("Restore", key=f"restore_{token}"):
        service.set_status(token, "pending", datetime.now())
        _finish("Task restored.")
    if actions[-1].button("Delete", key=f"delete_task_{token}"):
        st.session_state.delete_task = token
        st.rerun()


def render_tasks(service: TaskService) -> None:
    st.header("Tasks")
    if notice := st.session_state.pop("task_notice", None):
        st.success(notice)
    try:
        editing = st.session_state.get("editing_task")
        if editing is not None:
            task = service.get(editing)
            if task:
                task_form(service, task)
                return
            st.session_state.pop("editing_task", None)
        with st.expander("New task"):
            task_form(service)
        view = st.radio(
            "Show", ("Active", "Completed", "Cancelled", "All"), horizontal=True
        )
        tasks = service.list_tasks(view)
        if not tasks:
            st.info("No tasks in this view.")
        for task in tasks:
            st.subheader(task.title)
            st.caption(
                f"Due {task.deadline:%a %d %b %Y, %H:%M} · "
                f"{task.priority.title()} priority · {task.category}"
            )
            st.write(
                f"{task.status.replace('_', ' ').title()} · "
                f"{duration(task.scheduled_minutes)} scheduled of "
                f"{duration(task.estimated_minutes)}"
            )
            if task.description:
                st.text(task.description)
            _task_actions(service, task)
    except InputValidationError as error:
        st.error(str(error))
