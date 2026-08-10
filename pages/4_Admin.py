from collections import Counter

import pandas as pd
import streamlit as st

from core import charts
from core.telemetry import load_events, log_page_view_once

st.title("Admin")
st.caption(
    "Engagement-monitoring bonus page. Every row below comes from real usage of this "
    "app -- page views, players opened, filters used, comparisons built -- logged to a "
    "local SQLite file (`data/engagement.db`) as it happens. Nothing here is seeded or "
    "fabricated; browse the other pages and refresh this one to see it grow."
)

events = load_events()

if events.empty:
    # Checked before logging this very visit -- otherwise the Admin page's
    # own page-view event would make `events` non-empty on every load,
    # including the truly first one, and this message would never show.
    st.info(
        "No activity logged yet. Browse Shooting, Pick & Roll, or Player Comparison for a "
        "bit, then come back — every page view, player opened, filter used, and comparison "
        "built is logged here automatically."
    )
    st.stop()

log_page_view_once("Admin")

col1, col2, col3, col4 = st.columns(4)
col1.metric("Sessions", events["session_id"].nunique())
col2.metric("Events logged", len(events))
span_days = (events["ts"].max() - events["ts"].min()).days + 1
col3.metric("Days of activity", span_days)
players_viewed = 0
if "meta_player_name" in events.columns:
    players_viewed = events.loc[events["event_type"] == "player_view", "meta_player_name"].nunique()
col4.metric("Distinct players viewed", players_viewed)

st.subheader("Activity over time")
daily = events.set_index("ts").resample("D").size().rename("Events")
st.bar_chart(daily)

left, right = st.columns(2)

with left:
    st.subheader("Page views")
    page_counts = events[events["event_type"] == "page_view"]["page"].value_counts()
    if page_counts.empty:
        st.caption("No page views logged yet.")
    else:
        st.plotly_chart(
            charts.labeled_bar(page_counts.index.tolist(), page_counts.to_numpy().tolist(),
                               value_fmt="{:.0f}", title="Page views by page"),
            config={"displayModeBar": False}, key="admin_page_views",
        )

with right:
    st.subheader("Filter usage")
    filter_counts = events[events["event_type"] == "filter_use"]["page"].value_counts()
    if filter_counts.empty:
        st.caption("No filter usage logged yet.")
    else:
        st.plotly_chart(
            charts.labeled_bar(filter_counts.index.tolist(), filter_counts.to_numpy().tolist(),
                               value_fmt="{:.0f}", title="Sessions that used filters, by page"),
            config={"displayModeBar": False}, key="admin_filter_usage",
        )

st.subheader("Most-viewed players")
player_views = events[events["event_type"] == "player_view"]
if player_views.empty:
    st.caption("No player depth views logged yet.")
else:
    top = player_views["meta_player_name"].value_counts().head(10)
    st.plotly_chart(
        charts.labeled_bar(top.index.tolist(), top.to_numpy().tolist(),
                           value_fmt="{:.0f}", title="Top 10 players by depth-view opens"),
        config={"displayModeBar": False}, key="admin_top_players",
    )

st.subheader("Player comparisons")
comparisons = events[events["event_type"] == "comparison_view"]
if comparisons.empty:
    st.caption("No comparisons logged yet.")
else:
    counts = Counter(
        name for names in comparisons["meta_player_names"] if isinstance(names, list)
        for name in names
    )
    if counts:
        top_compared = pd.Series(counts).sort_values(ascending=False).head(10)
        st.plotly_chart(
            charts.labeled_bar(top_compared.index.tolist(), top_compared.to_numpy().tolist(),
                               value_fmt="{:.0f}", title="Players appearing most often in comparisons"),
            config={"displayModeBar": False}, key="admin_top_compared",
        )
    comp_table = comparisons[["ts", "session_id", "meta_player_names", "meta_player_count"]].copy()
    comp_table["meta_player_names"] = comp_table["meta_player_names"].apply(
        lambda names: ", ".join(names) if isinstance(names, list) else names
    )
    comp_table = comp_table.rename(columns={
        "ts": "When", "session_id": "Session", "meta_player_names": "Players",
        "meta_player_count": "# Players",
    }).sort_values("When", ascending=False)
    st.dataframe(comp_table, hide_index=True, width="stretch")

st.subheader("Recent activity")
show_cols = ["ts", "session_id", "event_type", "page"]
meta_cols = [c for c in events.columns if c.startswith("meta_")]
recent = events.sort_values("ts", ascending=False).head(200)[show_cols + meta_cols].rename(
    columns={"ts": "When", "session_id": "Session", "event_type": "Event", "page": "Page"}
)
st.dataframe(recent, hide_index=True, width="stretch", height=400)
