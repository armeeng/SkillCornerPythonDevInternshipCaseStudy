import streamlit as st

from core.loader import load_merged

st.set_page_config(page_title="SkillCorner Basketball Explorer", layout="wide")

st.title("SkillCorner Basketball Explorer")
st.write(
    "Season-level offensive aggregates for the 2024-2025 Spanish Liga ACB season "
    "-- pick-and-roll creation and shooting efficiency, per player."
)

df = load_merged()

col1, col2, col3 = st.columns(3)
col1.metric("Players", len(df))
col2.metric("Teams", df["team_name"].nunique())
col3.metric(
    "Players with both shooting and pick-and-roll data",
    int((df["has_picks_data"] & df["has_shots_data"]).sum()),
)

st.markdown(
    """
Use the sidebar to navigate:
- **Shooting Efficiency** -- shot selection, shot quality, and shot type by player
- **Pick-and-Roll Creation** -- ball-handler and screener performance by defensive coverage
- **Player Profile** -- side-by-side comparison across both datasets
"""
)
