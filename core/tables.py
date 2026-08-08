"""The 'everything else' view: every glossary column not already spent on
a hero chart, rendered as one searchable, filterable table. This is the
mechanism that lets the app use close to 100% of the ~830 documented
metrics without cramming all of them into charts.
"""
import pandas as pd
import streamlit as st

from core.glossary import MetricRegistry

# core.loader.load_merged() prefixes every source column this way -- the
# glossary itself has no prefix, so lookups have to add it back on.
COLUMN_PREFIX = {"picks_offense": "picks_", "shots_offense": "shots_"}


def render_metric_table(df: pd.DataFrame, registry: MetricRegistry, dataset: str,
                         used_columns: set[str], role: str | None = None,
                         id_column: str = "player_name") -> None:
    meta = registry.unused_columns(dataset, used_columns, role=role)
    if meta.empty:
        st.caption("Every metric for this dataset already appears in a chart above.")
        return

    categories = sorted(meta["category"].dropna().unique())
    chosen = st.multiselect("Categories", categories, key=f"{dataset}_{role}_table_categories")
    search = st.text_input("Search metrics", key=f"{dataset}_{role}_table_search")

    visible = meta[meta["category"].isin(chosen)] if chosen else meta
    if search:
        visible = visible[visible["display_name"].str.contains(search, case=False, na=False)]

    prefix = COLUMN_PREFIX[dataset]
    merged_cols = prefix + visible["column"]
    keep = merged_cols.isin(df.columns)
    visible, merged_cols = visible[keep], merged_cols[keep]

    cols = [id_column] + merged_cols.tolist()
    display_df = df[cols].rename(columns=dict(zip(merged_cols, visible["display_name"])))
    st.dataframe(display_df, width="stretch")

    with st.expander(f"Metric definitions ({len(visible)} shown)"):
        for _, row in visible.iterrows():
            st.markdown(f"**{row['display_name']}** — {row['definition']}")
