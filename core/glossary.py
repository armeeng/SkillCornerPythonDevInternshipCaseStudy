"""Metadata layer over metric_glossary.csv.

Column-name lists that would otherwise be hardcoded per page (which
coverage types exist for a Ball Handler, what a metric is called, why a
metric is defined the way it is) come from this file at runtime instead
-- so the app can't drift out of sync with the glossary, and a metric
added to the glossary becomes discoverable everywhere automatically.
"""
from pathlib import Path

import pandas as pd
import streamlit as st

GLOSSARY_PATH = Path(__file__).resolve().parent.parent / "data" / "glossary" / "metric_glossary.csv"


@st.cache_data
def load_glossary() -> pd.DataFrame:
    return pd.read_csv(GLOSSARY_PATH)


def _base_label(display_name: str, split_value) -> str:
    """Strip a split's text out of display_name to get its metric family.

    picks_offense splits append " (Split Value)" (e.g. "... (vs Switch)");
    shots_offense splits prepend "Split Value - " (e.g. "At the Rim - ...").
    Verified against both datasets -- see conversation history. Falls back
    to the untouched display_name (its own one-row family) if neither
    pattern matches, rather than guessing.
    """
    if pd.isna(split_value):
        return display_name
    suffix = f" ({split_value})"
    if display_name.endswith(suffix):
        return display_name[: -len(suffix)]
    prefix = f"{split_value} - "
    if display_name.startswith(prefix):
        return display_name[len(prefix):]
    return display_name


class MetricRegistry:
    """Read-only lookups over the glossary, keyed by column name."""

    def __init__(self, glossary: pd.DataFrame):
        g = glossary.copy()
        g["metric_family"] = [
            _base_label(dn, sv) for dn, sv in zip(g["display_name"], g["split_value"])
        ]
        self._g = g.set_index("column", drop=False)

    def display_name(self, column: str) -> str:
        return self._g.at[column, "display_name"]

    def display_name_for_merged_column(self, merged_column: str) -> str:
        """merged_column is a core.loader.load_merged() column, e.g.
        "shots_fg_percentage" -- strips the picks_/shots_ prefix load_merged
        adds and looks up the original glossary display_name."""
        for prefix in ("picks_", "shots_"):
            if merged_column.startswith(prefix):
                return self.display_name(merged_column[len(prefix):])
        return merged_column

    def definition(self, column: str) -> str:
        return self._g.at[column, "definition"]

    def category(self, column: str) -> str:
        return self._g.at[column, "category"]

    def base_metrics(self, dataset: str, role: str | None = None) -> list[str]:
        """Columns with no split applied -- the ~20-30 headline metrics
        that belong in KPI rows, as opposed to the vs-coverage / at-location
        / shot-type variants of the same metric."""
        df = self._g[(self._g["dataset"] == dataset) & (self._g["split_type"].isna())]
        df = df[df["role"] == role] if role is not None else df[df["role"].isna()]
        return df["column"].tolist()

    def split_family(self, dataset: str, role: str | None, metric_family: str,
                      split_type: str) -> dict[str, str]:
        """{split_value: column} for one metric across one split dimension.

        e.g. metric_family="Ball Handler - Points Per Pick", split_type=
        "Defensive coverage" -> {"vs Switch": "handler_ppp_vs_switch", ...}.
        Feeds core.charts.slicer_bar so a chart is built by asking the
        glossary "what are this metric's values across X" rather than by
        hand-listing column names per coverage type.
        """
        df = self._g[
            (self._g["dataset"] == dataset)
            & (self._g["split_type"] == split_type)
            & (self._g["metric_family"] == metric_family)
        ]
        if role is not None:
            df = df[df["role"] == role]
        return dict(zip(df["split_value"], df["column"]))

    def unused_columns(self, dataset: str, used: set[str],
                       role: str | None = None) -> pd.DataFrame:
        """Every glossary row for `dataset` not already spent on a hero
        chart -- the source for each page's comprehensive metric table,
        which is how the app covers close to 100% of the glossary without
        cramming every column into a chart. Identifier/Playing Time rows
        are excluded (they're filter controls, not explorable metrics).
        Pass role to keep a Ball-Handler-only or Screener-only view from
        showing the other role's columns.
        """
        df = self._g[
            (self._g["dataset"] == dataset)
            & (~self._g["category"].isin(["Identifier", "Playing Time"]))
            & (~self._g["column"].isin(used))
        ]
        if role is not None:
            df = df[df["role"] == role]
        return df


@st.cache_resource
def get_registry() -> MetricRegistry:
    return MetricRegistry(load_glossary())
