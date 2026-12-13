"""Compose the database, event service and Streamlit presentation."""

import streamlit as st
from sqlalchemy.exc import SQLAlchemyError

from src.database.db import check_database_health, initialize_database
from src.database.preferences_repository import PreferencesRepository
from src.database.reminder_repository import ReminderRepository
from src.database.repositories import EventRepository
from src.database.task_repository import TaskRepository
from src.models.recurrence import RecurrenceValidationError
from src.services.event_service import EventService, EventStorageError
from src.services.preferences_service import PreferencesService
from src.services.reminder_service import ReminderService, ReminderStorageError
from src.services.schedule_service import ScheduleService
from src.services.scheduling_service import SchedulingService
from src.services.task_service import TaskService
from src.ui.calendar import local_today, render_calendar, render_today
from src.ui.insights import render_insights
from src.ui.navigation import navigation, render_editor
from src.ui.settings import render_settings
from src.ui.tasks import render_tasks


def main() -> None:
    st.set_page_config(page_title="PlanLayer", page_icon=":material/calendar_month:")
    page = navigation()

    try:
        engine = initialize_database()
    except (OSError, SQLAlchemyError):
        st.error("Database unavailable. Check access to the local data directory.")
        return

    try:
        if not check_database_health(engine):
            st.error("Database connection check failed.")
            return
        events = EventService(EventRepository(engine))
        reminders = ReminderService(ReminderRepository(engine))
        preferences = PreferencesService(PreferencesRepository(engine))
        tasks = TaskRepository(engine)
        if page == "Settings":
            render_settings(preferences)
            return
        schedule = ScheduleService(events, reminders, preferences.get(), tasks)
        if page == "Tasks":
            render_tasks(TaskService(tasks), SchedulingService(tasks, schedule))
            return
        if page == "Insights":
            render_insights(schedule, TaskService(tasks), local_today())
            return
        if page == "Today":
            render_today(schedule)
            return
        if page == "Calendar":
            render_calendar(schedule)
            return
        render_editor(events, reminders, schedule, TaskService(tasks))
    except (
        EventStorageError,
        ReminderStorageError,
        RecurrenceValidationError,
    ) as error:
        st.error(str(error))
    except SQLAlchemyError:
        st.error("Could not access your saved plans. Please try again.")
    finally:
        engine.dispose()


if __name__ == "__main__":
    main()
