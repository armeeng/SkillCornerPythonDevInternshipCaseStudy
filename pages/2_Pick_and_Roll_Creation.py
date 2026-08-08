import streamlit as st

from core.charts import kpi_row
from core.filters import apply_filters, sidebar_filters
from core.glossary import get_registry
from core.loader import load_merged
from core.tables import render_metric_table

st.set_page_config(page_title="Pick-and-Roll Creation", layout="wide")
st.title("Pick-and-Roll Creation")

registry = get_registry()
df = load_merged()
df = df[df["has_picks_data"]]

role = st.radio("Role", ["Ball Handler", "Screener"], horizontal=True)
prefix = "picks_handler_" if role == "Ball Handler" else "picks_screener_"

event_col = f"{prefix}total_picks"
filters = sidebar_filters(df, event_col=event_col, event_label="picks")
filtered = apply_filters(df, filters, event_col=event_col)

headline = [f"{prefix}total_picks", f"{prefix}ppp", f"{prefix}score_rate",
            f"{prefix}turnover_rate", f"{prefix}success_rate"]
kpi_row(filtered, [(c, registry.display_name_for_merged_column(c)) for c in headline])

st.divider()
st.subheader("How the Possession Ends")
st.info("TODO: stacked bar of score / assist / turnover / foul / pass-only / "
        "no-outcome shares (the Outcome category).")

st.subheader("Performance vs. Coverage")
coverage_options = "Switch/Blitz/Ice/Over/Under" if role == "Ball Handler" else "Switch/Blitz/Ice/Show/Soft"
st.info(f"TODO: PPP or score-rate sliced by defensive coverage "
        f"({coverage_options} for {role}).")

st.subheader("Screen Location")
st.info("TODO: PPP/score-rate at Middle / Step-Up / Wing.")

if role == "Ball Handler":
    st.subheader("Playmaking Detail")
    st.info("TODO: assist-rate vs. assist-opportunity-rate, and assists-to-screener "
            "vs. assists-to-other.")

st.divider()
st.subheader("Full Pick-and-Roll Metric Table")
used_raw = {c.split("_", 1)[1] for c in headline}
render_metric_table(filtered, registry, dataset="picks_offense",
                     used_columns=used_raw, role=role)
