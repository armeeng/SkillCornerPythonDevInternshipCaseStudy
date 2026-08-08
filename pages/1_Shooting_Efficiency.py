import streamlit as st

from core.charts import kpi_row
from core.filters import apply_filters, sidebar_filters
from core.glossary import get_registry
from core.loader import load_merged
from core.tables import render_metric_table

st.set_page_config(page_title="Shooting Efficiency", layout="wide")
st.title("Shooting Efficiency")

registry = get_registry()
df = load_merged()
df = df[df["has_shots_data"]]

filters = sidebar_filters(df, event_col="shots_attempts", event_label="shot attempts")
filtered = apply_filters(df, filters, event_col="shots_attempts")

headline = ["shots_attempts", "shots_fg_percentage", "shots_efg_percentage",
            "shots_points_per_shot", "shots_three_pa_rate"]
kpi_row(filtered, [(c, registry.display_name_for_merged_column(c)) for c in headline])

st.divider()
st.subheader("Shot Selection")
st.info("TODO: attempt-share + FG% by zone, toggle between SkillCorner's 4-zone "
        "view and the NBA-convention 5-zone view.")

st.subheader("Shot Quality")
st.info("TODO: FG% / points-per-shot across the 5-level Contest Level "
        "(Blocked/Light/Open/Plus/Average).")

st.subheader("Shot Creation")
st.info("TODO: Catch & Shoot vs. Off-the-Dribble -- volume share + efficiency.")

st.subheader("Shot Type")
st.info("TODO: multiselect of all 14 shot types, pre-populated with the "
        "5-6 most common.")

st.divider()
st.subheader("Full Shooting Metric Table")
# `headline` is the only thing charted so far -- add each chart's columns
# here as the TODO sections above get built, so the table never shows a
# metric that's already covered elsewhere on the page.
used_raw = {c.split("_", 1)[1] for c in headline}
render_metric_table(filtered, registry, dataset="shots_offense", used_columns=used_raw)
