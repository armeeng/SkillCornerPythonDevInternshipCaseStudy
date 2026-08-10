"""Group-score engine: shrinkage-adjusted rates, displayed as percentiles.

Every number on the overview tables and player cards is produced here;
pages and profile renderers only display what this module computes.

Method (replaces the old per-member sample-size gates + qualified-pool
system, which the reviewer-facing README used to have to explain in six
separate concepts -- population, gate, NaN, qualification, pool mean,
pool percentile -- and which was confusing precisely because a
player's group score used a different number of members depending on
which gates he happened to clear):

- The population for every score is simply "every player who has this
  dataset's data" (has_shots_data / has_picks_data) -- full stop. No
  minimum games/attempts/picks threshold gates the population anymore.
- Every member metric is shrunk toward a REPLACEMENT-LEVEL baseline
  (the 20th percentile of performance across the population) in
  proportion to how much data the player has:
      shrunk = (n * raw + k * replacement) / (n + k)
  n is the metric's own natural sample size (attempts, picks, games --
  whichever the rate is "per"), k is how many pseudo-observations of
  replacement-level performance the prior is worth. k values reuse the
  old, already-reasoned-through gate thresholds (20 shot attempts, 15
  picks-in-pick attempts, etc.) so a player with n=0 reads as
  replacement level and a player with n>>k reads as ~his own rate.
- Because shrinkage always produces a defined value (n=0 just yields
  replacement level exactly), every member always participates in its
  group's composite -- there is no more NaN-skipping, and two players
  are never averaging a different number of members.
- Group composite = mean of member z-scores (z computed against the
  shrunk values across the population). Displayed score = percentile
  rank of the composite, 0-100. Overall = percentile rank of the mean
  of group composites (still equal-weighted; revisit later).

Shrinkage is strictly an internal ranking device: it feeds z-scores,
composites, and every percentile (member-level and group-level). Any
*value* displayed to the user -- the "Value" column in a percentile
table, a depth-view caption, a chart label -- is always the player's
real, unshrunk number. It's normal and expected for a low-volume
player to show a real number like "33%" next to a percentile that
reads much lower than 33% would suggest -- that gap *is* the sample-size
signal; the percentile says "don't fully trust this yet," the value
says "this is what actually happened."
"""
from dataclasses import dataclass
from typing import Callable

import numpy as np
import pandas as pd
import streamlit as st

from core.loader import load_merged

Series = pd.Series
Frame = pd.DataFrame

REPLACEMENT_PERCENTILE = 0.20  # "freely available" level = bottom-quintile performer


@dataclass(frozen=True)
class Member:
    label: str
    value: Callable[[Frame], Series]   # raw metric, one row per player
    n: Callable[[Frame], Series]        # the metric's own sample size (its "per")
    k: float                             # shrinkage strength, in units of n
    direction: int = 1                   # -1 when lower is better (e.g. turnover rate)


def _col(name: str) -> Callable[[Frame], Series]:
    return lambda df: df[name]


def _per_game(name: str) -> Callable[[Frame], Series]:
    return lambda df: df[name] / df["games_played"]


def _ratio(num: str, den: str) -> Callable[[Frame], Series]:
    return lambda df: df[num] / df[den].where(df[den] > 0)


def _count(name: str) -> Callable[[Frame], Series]:
    return lambda df: df[name].fillna(0)


def _sum_count(names: list[str]) -> Callable[[Frame], Series]:
    return lambda df: sum(df[c].fillna(0) for c in names)


def _games(df: Frame) -> Series:
    return df["games_played"]


SHOOTING_GROUPS: dict[str, list[Member]] = {
    "Efficiency": [
        Member("eFG%", _col("shots_efg_percentage"), _count("shots_attempts"), 20),
        Member("Points Per Shot", _col("shots_points_per_shot"), _count("shots_attempts"), 20),
        Member("2PT%", _col("shots_two_pt_percentage"), _count("shots_two_attempts"), 20),
        Member("3PT%", _col("shots_three_pt_percentage"), _count("shots_three_attempts"), 20),
    ],
    "Free Throws": [
        Member("FT%", _col("shots_ft_percentage"), _count("shots_ft_attempts"), 20),
        Member("FT Rate (FTA/FGA)", _ratio("shots_ft_attempts", "shots_attempts"),
               _count("shots_attempts"), 20),
    ],
    "Scoring": [
        Member("Points / Game", _per_game("shots_total_points"), _games, 10),
    ],
    "Volume": [
        Member("Attempts / Game", _per_game("shots_attempts"), _games, 10),
    ],
}

SHOOTING_GROUP_ORDER = ["Overall", "Efficiency", "Free Throws", "Scoring", "Volume"]
PNR_GROUP_ORDER = ["Overall", "Efficiency", "Playmaking", "Scoring", "Shooting", "Volume"]

ROLE_PREFIX = {"Ball Handler": "picks_handler_", "Screener": "picks_screener_"}


def pnr_groups(role: str) -> dict[str, list[Member]]:
    p = ROLE_PREFIX[role]
    picks_n = _count(f"{p}total_picks")
    if role == "Ball Handler":
        playmaking = [
            Member("Assist Rate", _col(f"{p}assist_rate"), picks_n, 25),
            Member("Assist Opportunity Rate", _col(f"{p}assist_opportunity_rate"), picks_n, 25),
        ]
    else:
        playmaking = [
            Member("Assist Rate", _col(f"{p}assist_rate"), picks_n, 25),
            Member("Assist Opportunity %", _col(f"{p}assist_opportunity_pct"), picks_n, 25),
        ]
    return {
        "Efficiency": [
            # Team Points Per Pick: his own scoring PLUS the points his
            # teammates scored off his assists out of the action (the
            # dataset's {p}ppp). Individual Points Per Pick: his own scoring
            # only (field points + FTs, no assist credit) -- the two can
            # diverge a lot for a pass-first player, which is exactly the
            # point of showing both rather than one blended number.
            Member("Team Points Per Pick", _col(f"{p}ppp"), picks_n, 25),
            Member("Individual Points Per Pick",
                   lambda df, p=p: (df[f"{p}field_points_in_pick"] + df[f"{p}ft_mades_in_pick"])
                                    / df[f"{p}total_picks"].where(df[f"{p}total_picks"] > 0),
                   picks_n, 25),
            Member("Pick Success Rate", _col(f"{p}success_rate"), picks_n, 25),
            Member("Turnover Rate", _col(f"{p}turnover_rate"), picks_n, 25, direction=-1),
            Member("Points Per Shot in Picks", _col(f"{p}points_per_shot_in_pick"),
                   _count(f"{p}fga_in_pick"), 15),
        ],
        "Playmaking": playmaking,
        "Scoring": [
            # Individual points only (field points + FTs) -- {p}points would
            # also count teammates' points off this player's assists, which
            # Playmaking already credits; using it here would double-count.
            Member("Individual Points in Picks / Game",
                   lambda df, p=p: (df[f"{p}field_points_in_pick"]
                                    + df[f"{p}ft_mades_in_pick"]) / df["games_played"],
                   _games, 10),
        ],
        "Shooting": [
            Member("2PT% in Picks", _col(f"{p}fg2_pct"),
                   _sum_count([f"{p}score_2pt", f"{p}miss_2pt"]), 15),
            Member("3PT% in Picks", _col(f"{p}fg3_pct"),
                   _sum_count([f"{p}score_3pt", f"{p}miss_3pt"]), 15),
            Member("FT% in Picks", _ratio(f"{p}ft_mades_in_pick", f"{p}ft_attempts_in_pick"),
                   _count(f"{p}ft_attempts_in_pick"), 10),
        ],
        "Volume": [
            Member("Picks / Game", _per_game(f"{p}total_picks"), _games, 10),
        ],
    }


def score_col(group: str) -> str:
    return f"score__{group}"


def member_pct_col(group: str, label: str) -> str:
    return f"pct__{group}__{label}"


def member_val_col(group: str, label: str) -> str:
    return f"val__{group}__{label}"


def _percentile(values: Series) -> Series:
    """Midpoint percentile rank (0-100) against the full population."""
    pool = np.sort(values.dropna().to_numpy(dtype=float))
    if len(pool) == 0:
        return pd.Series(np.nan, index=values.index)
    v = values.to_numpy(dtype=float)
    left = np.searchsorted(pool, v, side="left")
    right = np.searchsorted(pool, v, side="right")
    pct = (left + right) / (2 * len(pool)) * 100
    return pd.Series(pct, index=values.index).where(values.notna())


def _shrink(raw: Series, n: Series, k: float, direction: int) -> Series:
    """Blend raw toward replacement level, weighted by n vs k.

    Replacement level is computed in "goodness" space (raw * direction)
    so the 20th percentile always means "20th percentile of quality",
    regardless of whether high or low raw values are good.
    """
    goodness = raw * direction
    replacement_goodness = goodness.quantile(REPLACEMENT_PERCENTILE)
    replacement_raw = replacement_goodness * direction
    n = n.fillna(0).clip(lower=0)
    raw_filled = raw.fillna(replacement_raw)
    return (n * raw_filled + k * replacement_raw) / (n + k)


def _compute(df: Frame, groups: dict[str, list[Member]]) -> Frame:
    out: dict[str, Series] = {}
    group_composites: dict[str, Series] = {}
    for group, members in groups.items():
        member_zs = []
        for m in members:
            raw = m.value(df)
            shrunk = _shrink(raw, m.n(df), m.k, m.direction)
            goodness = shrunk * m.direction
            mu, sigma = goodness.mean(), goodness.std(ddof=0)
            z = (goodness - mu) / sigma if sigma else pd.Series(0.0, index=df.index)
            member_zs.append(z)
            # Displayed "Value" is the player's real, unshrunk number --
            # shrinkage only feeds the z-score/composite/percentile math.
            # A scout should never see a stat that isn't what actually
            # happened; the percentile bar is where sample-size confidence
            # shows up, not the number itself.
            out[member_val_col(group, m.label)] = raw
            out[member_pct_col(group, m.label)] = _percentile(goodness)
        composite = pd.concat(member_zs, axis=1).mean(axis=1)
        group_composites[group] = composite
        out[score_col(group)] = _percentile(composite)
    overall = pd.concat(group_composites.values(), axis=1).mean(axis=1)
    out[score_col("Overall")] = _percentile(overall)
    return pd.DataFrame(out, index=df.index)


@st.cache_data
def shooting_scores() -> Frame:
    """Every player with shot data, plus score/pct/val columns. Scores
    are always relative to the full population -- there is no
    threshold that changes who's included or how scores are computed."""
    df = load_merged()
    df = df[df["has_shots_data"]].reset_index(drop=True)
    return pd.concat([df, _compute(df, SHOOTING_GROUPS)], axis=1)


@st.cache_data
def pnr_scores(role: str) -> Frame:
    df = load_merged()
    df = df[df["has_picks_data"]].reset_index(drop=True)
    return pd.concat([df, _compute(df, pnr_groups(role))], axis=1)
