import streamlit as st

from src.engine.recommendations import Recommendation


def render_preparation(load: float, notes: list[Recommendation]) -> None:
    st.header("Preparing Tomorrow")
    st.caption(f"{load:.0f}% of your waking hours planned · Suggestions only")
    columns = st.columns(2)
    index = 0
    for note in notes:
        when = ""
        if start := note.suggested_start:
            when = f" · {start:%a %H:%M}"
            if end := note.suggested_end:
                when += end.strftime(
                    " – %H:%M" if end.date() == start.date() else " – %a %H:%M"
                )
        if note.priority == "high":
            st.warning(f"{note.title}: {note.explanation}")
        else:
            panel = columns[index % 2]
            panel.markdown(f"**{note.title}**{when}")
            panel.caption(note.explanation)
            index += 1
