import streamlit as st

from core.glossary import get_registry
from core.loader import load_merged

st.set_page_config(page_title="Player Profile", layout="wide")
st.title("Player Profile")
st.caption("Compare up to 4 players across both shooting and pick-and-roll data.")

registry = get_registry()
df = load_merged()

players = st.multiselect(
    "Players", sorted(df["player_name"].dropna().unique()), max_selections=4
)

if not players:
    st.info("Pick one or more players above to compare.")
    st.stop()

# Curated headline columns from both datasets -- the cross-dataset
# equivalent of each page's KPI row. TODO: expand once the PnR/Shooting
# hero charts are finalized, so this profile mirrors the same metrics.
HEADLINE_COLUMNS = [
    "shots_attempts", "shots_fg_percentage", "shots_efg_percentage",
    "shots_points_per_shot", "shots_three_pa_rate",
    "picks_handler_total_picks", "picks_handler_ppp", "picks_handler_score_rate",
    "picks_handler_assist_rate", "picks_handler_turnover_rate",
    "picks_screener_total_picks", "picks_screener_ppp", "picks_screener_score_rate",
]

subset = df[df["player_name"].isin(players)].set_index("player_name")
available = [c for c in HEADLINE_COLUMNS if c in subset.columns]
comparison = subset[available].T
comparison.index = [registry.display_name_for_merged_column(c) for c in comparison.index]
st.dataframe(comparison, width="stretch")
