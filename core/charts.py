"""Generic, reusable chart builders.

Pages compose charts from these instead of writing bespoke Plotly calls
per metric -- one bar-chart function serves the "PPP by coverage" chart,
the "screen location" chart, and the "shot zone" chart, since they're all
the same shape: one metric, sliced by one category. Only kpi_row is
implemented so far; the rest are stubs to fill in once we've settled on
exact chart designs for each page.
"""
import pandas as pd
import plotly.graph_objects as go
import streamlit as st


def kpi_row(df: pd.DataFrame, metrics: list[tuple[str, str]]) -> None:
    """Render a row of st.metric() cards, one per (column, label) pair,
    each showing the mean across the currently filtered players."""
    cols = st.columns(len(metrics))
    for col, (column, label) in zip(cols, metrics):
        series = df[column].dropna()
        value = series.mean() if not series.empty else None
        col.metric(label, f"{value:.2f}" if value is not None else "N/A")


def slicer_bar(df: pd.DataFrame, family: dict[str, str], title: str,
               agg: str = "mean") -> go.Figure:
    """One bar per split_value (e.g. per coverage type), height =
    agg(column) across the filtered player selection. `family` is a
    core.glossary.MetricRegistry.split_family() result: {split_value:
    column}. TODO: implement once we settle on styling for this page."""
    raise NotImplementedError


def outcome_funnel(df: pd.DataFrame, outcome_cols: dict[str, str], title: str) -> go.Figure:
    """Stacked view of how picks end: score / assist / turnover / foul /
    pass-only / no-outcome shares. TODO."""
    raise NotImplementedError


def scatter_volume_vs_efficiency(df: pd.DataFrame, x_col: str, y_col: str,
                                  size_col: str, hover_name: str = "player_name") -> go.Figure:
    """Volume on x, efficiency/rate on y, bubble size = sample size -- the
    shape used by the Shot Selection chart. TODO."""
    raise NotImplementedError
