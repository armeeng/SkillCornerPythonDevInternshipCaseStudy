"""Data access layer: cached CSV loading and the picks/shots join.

Nothing in here renders UI. Pages call these functions and pass the
resulting DataFrames to core.charts / core.tables.
"""
from pathlib import Path

import pandas as pd
import streamlit as st

DATA_DIR = Path(__file__).resolve().parent.parent / "data"
PICKS_PATH = DATA_DIR / "season_aggregates" / "SPAIN_2024-2025_picks_offense.csv"
SHOTS_PATH = DATA_DIR / "season_aggregates" / "SPAIN_2024-2025_shots_offense.csv"

# Identifier/context columns that exist in both source files and describe
# the player rather than his picks or shots -- these get coalesced into a
# single copy each instead of duplicated with picks_/shots_ prefixes.
SHARED_COLS = [
    "league", "season", "player_name", "team_name",
    "meta_team_id", "appearances", "is_traded", "games_played",
]


@st.cache_data
def load_picks() -> pd.DataFrame:
    return pd.read_csv(PICKS_PATH)


@st.cache_data
def load_shots() -> pd.DataFrame:
    return pd.read_csv(SHOTS_PATH)


@st.cache_data
def load_merged() -> pd.DataFrame:
    """One row per player, outer-joined on player_id.

    Every picks_offense column is prefixed `picks_`, every shots_offense
    column `shots_`, so there is never ambiguity about which dataset a
    metric came from. Players missing from one source file are kept (not
    dropped) and flagged via has_picks_data / has_shots_data, so a page
    can tell "no on-ball screens tracked" apart from "zero of everything" --
    conflating the two would silently corrupt any average or ranking that
    includes that player.
    """
    picks = load_picks()
    shots = load_shots()

    picks_pref = picks.add_prefix("picks_").rename(columns={"picks_player_id": "player_id"})
    shots_pref = shots.add_prefix("shots_").rename(columns={"shots_player_id": "player_id"})

    merged = pd.merge(picks_pref, shots_pref, on="player_id", how="outer")

    coalesced = {
        col: merged[f"picks_{col}"].combine_first(merged[f"shots_{col}"])
        for col in SHARED_COLS
    }
    drop_cols = [f"{src}_{col}" for col in SHARED_COLS for src in ("picks", "shots")]
    merged = merged.drop(columns=drop_cols)

    coalesced["has_picks_data"] = merged["player_id"].isin(picks["player_id"])
    coalesced["has_shots_data"] = merged["player_id"].isin(shots["player_id"])
    merged = pd.concat([merged, pd.DataFrame(coalesced)], axis=1).copy()

    id_cols = ["player_id", "player_name", "team_name", "league", "season",
               "meta_team_id", "appearances", "is_traded", "games_played",
               "has_picks_data", "has_shots_data"]
    other_cols = [c for c in merged.columns if c not in id_cols]
    return merged[id_cols + other_cols]
