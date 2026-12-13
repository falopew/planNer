from datetime import date

import streamlit as st

from src.engine.insights import Report
from src.services.insights_service import PERIODS, get_insights
from src.services.schedule_service import ScheduleService
from src.services.task_service import TaskService
from src.ui.formatting import duration


def _charts(report: Report) -> None:
    import plotly.graph_objects as go

    trend = go.Figure(
        go.Scatter(
            x=[day.day for day in report.load.days],
            y=[day.load_percent for day in report.load.days],
            mode="lines+markers",
            line_color="#28776D",
            hovertemplate="%{x|%d %b}: %{y:.1f}%<extra></extra>",
        )
    )
    trend.update_yaxes(range=[0, 101], ticksuffix="%")
    trend.update_layout(height=230, margin=dict(l=0, r=0, t=12, b=0))
    st.subheader("Daily load")
    st.plotly_chart(trend, config={"displayModeBar": False})
    categories = sorted(report.categories, key=report.categories.get)
    bars = go.Figure(
        go.Bar(
            x=[report.categories[c] / 60 for c in categories],
            y=categories,
            marker_color="#477B91",
            orientation="h",
            hovertemplate="%{y}: %{x:.1f} h<extra></extra>",
        )
    )
    bars.update_layout(
        height=max(165, len(categories) * 32), margin=dict(l=0, r=0, t=8, b=0)
    )
    bars.update_xaxes(ticksuffix=" h")
    st.subheader("Time by category")
    st.plotly_chart(bars, config={"displayModeBar": False})
    st.caption("Overlaps count once per category. Different categories can overlap.")


def render_insights(schedule: ScheduleService, tasks: TaskService, today: date) -> None:
    st.header("Insights")
    period = st.radio(
        "Period", PERIODS, horizontal=True, format_func=lambda n: f"Last {n} days"
    )
    report = get_insights(schedule, tasks, today, period)
    if report.empty:
        st.info("No planning history here yet. Add a plan or try a longer period.")
        return
    load = report.load
    st.caption(
        f"{load.days[0].day:%d %b} – {today:%d %b %Y} · "
        "Planned waking hours, including today"
    )
    a, b, c = st.columns(3)
    a.metric("Average load", f"{load.average:.1f}%")
    b.metric("Occupied", duration(report.occupied_minutes))
    c.metric("Free", duration(report.free_minutes))
    if report.occupied_minutes:
        st.caption(
            f"Busiest {load.busiest.day:%a %d %b} · "
            f"Lightest {load.lightest.day:%a %d %b}"
        )
        _charts(report)
    st.write(
        f"Fixed events: {duration(report.fixed_minutes)} · "
        f"Task blocks: {duration(report.task_minutes)} · "
        f"Reminders: {report.reminders}"
    )
    st.caption("Totals by type can overlap. Reminders never occupy time.")
    st.write(f"Tasks finished in this period: {report.finished_in_period}")
    st.subheader("Tasks due in this period")
    st.write(
        f"Completed: {report.completed} · Pending: {report.active} · "
        f"Cancelled: {report.cancelled}"
    )
    if total := report.completed + report.active:
        st.caption(
            f"{report.completed / total:.0%} completed, excluding cancellations."
        )
