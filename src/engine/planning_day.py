"""The planning day is named for its wake date, even after midnight."""

from datetime import date, datetime, time, timedelta

from src.models.preferences import Preferences


def validate_preferences(p: Preferences) -> None:
    times = (
        p.preferred_wake_time,
        p.lunch_window_start,
        p.lunch_window_end,
        p.dinner_window_start,
        p.dinner_window_end,
    )
    if any(not isinstance(t, time) or t.tzinfo is not None for t in times):
        raise ValueError("Choose local times for wake-up and both meal windows.")
    if (
        type(p.preferred_sleep_minutes) is not int
        or not 60 <= p.preferred_sleep_minutes <= 1200
    ):
        raise ValueError("Choose between 1 and 20 hours of sleep.")
    for minutes in (p.morning_preparation_minutes, p.default_commute_minutes):
        if type(minutes) is not int or not 0 <= minutes <= 1440:
            raise ValueError("Preparation and commute must be 0 to 1,440 minutes.")
    for name, start, end, minutes in (
        ("Lunch", p.lunch_window_start, p.lunch_window_end, p.lunch_duration_minutes),
        (
            "Dinner",
            p.dinner_window_start,
            p.dinner_window_end,
            p.dinner_duration_minutes,
        ),
    ):
        if end <= start:
            raise ValueError(f"{name} must end after it starts on the same day.")
        span = datetime.combine(date.min, end) - datetime.combine(date.min, start)
        if type(minutes) is not int or not 0 < minutes <= span.total_seconds() / 60:
            raise ValueError(
                f"Choose a positive duration that fits the {name.lower()} window."
            )


def awake_window(day: date, preferences: Preferences) -> tuple[datetime, datetime]:
    validate_preferences(preferences)
    wake = datetime.combine(day, preferences.preferred_wake_time)
    bedtime = (
        wake
        + timedelta(days=1)
        - timedelta(minutes=preferences.preferred_sleep_minutes)
    )
    return wake, bedtime
