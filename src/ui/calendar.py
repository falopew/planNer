"""Read-only agenda views. Selection and range filtering belong to services."""

from datetime import date, datetime, timedelta

import streamlit as st

from src.models.conflict import EventConflict
from src.models.event import Event
from src.models.free_gap import FreeGap
from src.models.items import CalendarItem
from src.models.recurrence import RecurrenceValidationError
from src.models.reminder import Reminder
from src.models.task import TaskBlock
from src.services.event_service import EventStorageError
from src.services.reminder_service import ReminderStorageError
from src.services.schedule_service import ScheduleService
from src.ui.formatting import duration
from src.ui.preparation import render_preparation

# Leave space for exclusive day/week ends at the limits of Python's date range.
MIN_DATE = date.min + timedelta(days=7)
MAX_DATE = date.max - timedelta(days=7)


def local_today() -> date:
    """Read the local clock only at the presentation boundary."""
    return date.today()


def _set_date(key: str, selected: date) -> None:
    st.session_state[key] = selected


def _open_tomorrow(today: date) -> None:
    st.session_state["page"] = "Calendar"
    st.session_state["calendar_view"] = "Day"
    st.session_state["day_date"] = today + timedelta(days=1)


def _date_navigation(key: str, today: date, week: bool = False) -> date | None:
    st.session_state.setdefault(key, today)
    selected = st.session_state[key]
    anchor = selected or today
    step = timedelta(days=7 if week else 1)
    unit = "Week" if week else "Day"
    previous, current, following = st.columns(3)
    previous.button(
        f"Previous {unit}",
        key=f"{key}_previous",
        on_click=_set_date,
        args=(key, anchor - step),
        disabled=anchor - step < MIN_DATE,
    )
    current.button(
        "Current Week" if week else "Today",
        key=f"{key}_current",
        on_click=_set_date,
        args=(key, today),
    )
    following.button(
        f"Next {unit}",
        key=f"{key}_next",
        on_click=_set_date,
        args=(key, anchor + step),
        disabled=anchor + step > MAX_DATE,
    )
    return st.date_input(
        "Select a date in the week" if week else "Select date",
        key=key,
        min_value=MIN_DATE,
        max_value=MAX_DATE,
    )


def _render_items(items: list[CalendarItem], empty_message: str) -> None:
    if not items:
        if empty_message == "No items":
            st.caption(empty_message)
        else:
            st.info(empty_message)
    for item in items:
        if isinstance(item, TaskBlock):
            st.caption(
                f"Scheduled task · {item.start_datetime:%d %b %H:%M} – "
                f"{item.end_datetime:%d %b %H:%M} · {duration(item.minutes)}"
            )
            st.subheader(item.title)
        elif isinstance(item, Event):
            with st.container(gap="xxsmall"):
                if item.start_datetime.date() == item.end_datetime.date():
                    interval = (
                        f"{item.start_datetime:%H:%M} – {item.end_datetime:%H:%M}"
                    )
                else:
                    # Preserve actual endpoints so overnight spans are unambiguous.
                    interval = (
                        f"{item.start_datetime:%d %b %Y %H:%M} – "
                        f"{item.end_datetime:%d %b %Y %H:%M}"
                    )
                st.caption(f"Fixed Event · {interval}")
                st.subheader(item.title)
                span = item.end_datetime - item.start_datetime
                st.caption(f"{item.category} · {duration(span.total_seconds() / 60)}")
                if item.location:
                    st.text(f"Location: {item.location}")
                if item.description:
                    st.text(item.description)
        else:
            # No bordered duration block: a reminder is a single instant.
            with st.container(
                horizontal=True, vertical_alignment="center", gap="small"
            ):
                st.subheader(f"🔔 {item.title}", width="content", anchor=False)
                st.caption(
                    f"Reminder · {item.reminder_datetime:%H:%M} · "
                    f"{item.category} · No occupied time",
                    width="content",
                )
            if item.description:
                st.text(item.description)


def _render_conflicts(conflicts: list[EventConflict]) -> None:
    if not conflicts:
        st.caption("No event conflicts in this view.")
        return
    label = (
        "event"
        if all(
            isinstance(c.first, Event) and isinstance(c.second, Event)
            for c in conflicts
        )
        else "schedule"
    )
    noun = "conflict" if len(conflicts) == 1 else "conflicts"
    st.warning(f"{len(conflicts)} {label} {noun} · No plans moved.")
    for conflict in conflicts:
        # Plain text prevents user titles from being interpreted as Markdown.
        st.text(
            f"{conflict.first.title} ↔ {conflict.second.title}\n"
            f"Overlap: {conflict.overlap_start:%d %b %Y %H:%M} – "
            f"{conflict.overlap_end:%d %b %Y %H:%M}\n"
            f"Starts: {conflict.first.start_datetime:%d %b %Y %H:%M} / "
            f"{conflict.second.start_datetime:%d %b %Y %H:%M}"
        )


def _render_gaps(day: date, gaps: list[FreeGap]) -> None:
    if not gaps:
        st.caption("No free time during waking hours.")
        return
    noun = "gap" if len(gaps) == 1 else "gaps"
    with st.expander(f"Free time · {len(gaps)} {noun} during waking hours"):
        for gap in gaps:
            start, end = gap.start_datetime, gap.end_datetime
            left = start.strftime("%H:%M" if start.date() == day else "%a %H:%M")
            right = end.strftime("%H:%M" if end.date() == day else "%a %H:%M")
            st.markdown(f"**{left} – {right}** · {duration(gap.duration_minutes)}")


def _render_day(service: ScheduleService, selected: date, today: bool = False) -> None:
    if not today:
        st.header(selected.strftime("%A, %d %B %Y"))
    agenda = service.get_day_agenda(selected)
    load = agenda.load
    a, b, c = st.columns(3)
    a.metric(f"Day load · {load.label}", f"{load.load_percent:.0f}%")
    b.metric("Free time", duration(load.free_minutes))
    if today:
        upcoming = service.next_item(
            agenda, datetime.combine(selected, datetime.now().time())
        )
        if upcoming:
            moment = (
                upcoming.reminder_datetime
                if isinstance(upcoming, Reminder)
                else upcoming.start_datetime
            )
            c.metric("Next item", moment.strftime("%H:%M"))
            c.caption(upcoming.title)
        else:
            c.metric("Next item", "None")
        a.caption(f"{duration(load.occupied_minutes)} occupied")
        st.divider()
        st.subheader("Today’s schedule")
    else:
        c.metric("Occupied", duration(load.occupied_minutes))
    _render_conflicts(agenda.conflicts)
    _render_gaps(selected, agenda.gaps)
    _render_items(agenda.items, "No plans or reminders for this day.")


def render_today(service: ScheduleService) -> None:
    today = local_today()
    left, right = st.columns([3, 1])
    left.header("Today")
    left.caption(today.strftime("%A, %d %B %Y"))
    right.button("Tomorrow", on_click=_open_tomorrow, args=(today,))
    try:
        _render_day(service, today, today=True)
        st.divider()
        render_preparation(*service.prepare_tomorrow(today))
    except (
        EventStorageError,
        ReminderStorageError,
        RecurrenceValidationError,
    ) as error:
        st.error(str(error))


def render_calendar(service: ScheduleService) -> None:
    view = st.radio(
        "Calendar view", ("Day", "Week"), horizontal=True, key="calendar_view"
    )
    week = view == "Week"
    selected = _date_navigation(
        "week_date" if week else "day_date", local_today(), week=week
    )
    if selected is None:
        st.info("Choose a date to see your schedule.")
        return
    try:
        if not week:
            _render_day(service, selected)
            return
        agenda = service.get_week_agenda(selected)
        days = agenda.days
        dates = list(days)
        st.header(f"Week: {dates[0]:%d %b %Y} – {dates[-1]:%d %b %Y}")
        load = agenda.load
        st.caption(
            f"Average load {load.average:.0f}% · Busiest: {load.busiest.day:%a} "
            f"· Lightest: {load.lightest.day:%a}"
        )
        _render_conflicts(agenda.conflicts)
        for daily in load.days:
            day = daily.day
            items = days[day]
            st.subheader(day.strftime("%A, %d %B"))
            st.caption(
                f"{daily.load_percent:.0f}% load · {duration(daily.free_minutes)} free"
            )
            if items:
                _render_gaps(day, agenda.gaps[day])
            _render_items(items, "No items")
    except (
        EventStorageError,
        ReminderStorageError,
        RecurrenceValidationError,
    ) as error:
        st.error(str(error))
