"""Task editing and explicit actions."""

from datetime import date, datetime, time, timedelta

import streamlit as st

from src.engine.scheduler import HORIZONS, Proposal
from src.models.task import CLOSED, PRIORITIES, FlexibleTask, TaskInput
from src.services.scheduling_service import SchedulingService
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


def _preview(proposal: Proposal, planner: SchedulingService) -> None:
    with st.container(border=True):
        st.subheader(f"Suggestion · {proposal.task.title}")
        st.write(proposal.explanation)
        for block in proposal.blocks:
            st.write(
                f"{block.start:%a %d %b, %H:%M} – {block.end:%a %H:%M} "
                f"· day load {block.load:.0%} · score {block.score:.2f}"
            )
        a, b = st.columns(2)
        if proposal.blocks and a.button("Accept schedule", type="primary"):
            planner.accept(proposal, datetime.now())
            _finish("Work scheduled.")
        if b.button("Reject" if proposal.blocks else "Dismiss"):
            _finish("Suggestion dismissed.")


def _planning(tasks: list[FlexibleTask], planner: SchedulingService) -> None:
    pending = [t for t in tasks if t.remaining_minutes > 0 and t.status not in CLOSED]
    if proposal := st.session_state.get("proposal"):
        _preview(proposal, planner)
    elif pending:
        with st.expander("Find time", expanded=True):
            a, b = st.columns([2, 1])
            task = a.selectbox(
                "Plan for",
                [None, *pending],
                format_func=lambda t: (
                    f"{t.title} · {t.deadline:%d %b %H:%M}"
                    if t
                    else "Best fit across active tasks"
                ),
            )
            horizon = b.selectbox("Look ahead (days)", HORIZONS)
            if st.button("Suggest schedule", type="primary"):
                st.session_state.proposal = planner.propose(
                    [task] if task else pending, datetime.now(), horizon
                )
                st.rerun()


def _blocks(task: FlexibleTask, planner: SchedulingService) -> None:
    for block in task.blocks:
        a, b = st.columns([3, 1])
        a.caption(
            f"Task block · {block.start_datetime:%a %d %b %H:%M} – "
            f"{block.end_datetime:%a %H:%M}"
        )
        if block.start_datetime >= datetime.now() and b.button(
            "Unschedule", key=f"remove_block_{block.id}"
        ):
            planner.unschedule(task.id, block.id, datetime.now())
            _finish("Block removed.")


def render_tasks(service: TaskService, planner: SchedulingService) -> None:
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
        _planning(tasks, planner)
        if not tasks:
            st.info("No tasks in this view.")
        for task in tasks:
            with st.container(gap="xxsmall"):
                st.subheader(task.title)
                st.write(
                    f"{task.status.replace('_', ' ').title()} · "
                    f"{duration(task.scheduled_minutes)} scheduled of "
                    f"{duration(task.estimated_minutes)}"
                )
                st.caption(
                    f"Due {task.deadline:%a %d %b %Y, %H:%M} · "
                    f"{task.priority.title()} priority · {task.category}"
                )
            if task.description:
                st.text(task.description)
            _blocks(task, planner)
            _task_actions(service, task)
    except InputValidationError as error:
        st.session_state.pop("proposal", None)
        st.error(str(error))
