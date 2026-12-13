from datetime import time

import streamlit as st

from src.models.preferences import Preferences
from src.services.preferences_service import PreferencesService


def _meal(name: str, start: time, end: time, minutes: int) -> tuple[time, time, int]:
    a, b, c = st.columns(3)
    return (
        a.time_input(f"{name} from", start),
        b.time_input(f"{name} until", end),
        c.number_input(f"{name} (min)", min_value=1, value=minutes),
    )


def render_settings(service: PreferencesService) -> None:
    st.header("Settings")
    p = service.get()
    with st.form("preferences"):
        st.subheader("Sleep & morning")
        st.caption("Used to estimate when to wake up and go to bed.")
        a, b, c = st.columns(3)
        wake = a.time_input("Wake time", p.preferred_wake_time)
        sleep = b.number_input(
            "Sleep (hours)", 1.0, 20.0, p.preferred_sleep_minutes / 60, step=0.25
        )
        prep = c.number_input(
            "Preparation (min)", min_value=0, value=p.morning_preparation_minutes
        )
        st.subheader("Commute")
        commute = st.number_input(
            "Travel time (min)",
            min_value=0,
            value=p.default_commute_minutes,
            help="Used for leave-by times when your first commitment has a location.",
        )
        st.subheader("Meals")
        lunch = _meal(
            "Lunch", p.lunch_window_start, p.lunch_window_end, p.lunch_duration_minutes
        )
        dinner = _meal(
            "Dinner",
            p.dinner_window_start,
            p.dinner_window_end,
            p.dinner_duration_minutes,
        )
        if st.form_submit_button("Save preferences", type="primary"):
            try:
                service.save(
                    Preferences(
                        preferred_wake_time=wake,
                        preferred_sleep_minutes=round(sleep * 60),
                        morning_preparation_minutes=prep,
                        default_commute_minutes=commute,
                        lunch_window_start=lunch[0],
                        lunch_window_end=lunch[1],
                        lunch_duration_minutes=lunch[2],
                        dinner_window_start=dinner[0],
                        dinner_window_end=dinner[1],
                        dinner_duration_minutes=dinner[2],
                    )
                )
            except ValueError as error:
                st.error(str(error))
            else:
                st.success("Preferences saved.")
