"""Player card and depth-view renderers.

Shared by the Shooting, Pick & Roll, and Player Comparison pages so a
player looks identical everywhere he appears. Every widget key is
namespaced by `key` so the same renderer can appear multiple times on
one page (comparison columns).

Sections are laid out as bordered containers (not st.divider()) per the
project's Streamlit style guide -- dividers read as heavy, and a
container groups a section's chart(s) + caption visually without a hard
line. Percentile lists render through st.dataframe + ProgressColumn
(native, always responsive) rather than a hand-built chart, since that
was the actual source of clipped/unreadable labels: a native table
reflows at any container width, a Plotly figure with manually
positioned text does not.
"""
import math

import pandas as pd
import streamlit as st

from core import charts
from core.scores import (
    PNR_GROUP_ORDER, ROLE_PREFIX, SHOOTING_GROUP_ORDER, member_pct_col,
    member_val_col, pnr_groups, score_col, SHOOTING_GROUPS,
)


def _isnan(v) -> bool:
    return v is None or (isinstance(v, float) and math.isnan(v))


def _pct(v, digits: int = 1) -> str:
    return "—" if _isnan(v) else f"{v * 100:.{digits}f}%"


def _num(v, digits: int = 2) -> str:
    return "—" if _isnan(v) else f"{v:.{digits}f}"


def _header(row: pd.Series, subtitle: str) -> None:
    st.markdown(f"#### {row['player_name']}")
    with st.container(horizontal=True):
        st.caption(f"{row['team_name']} · {int(row['games_played'])} games · {subtitle}")
        if bool(row.get("is_traded")):
            st.badge("Traded in-season", icon=":material/swap_horiz:", color="orange")


def _percentile_widget(items: list[tuple[str, float | None, str]]) -> None:
    df, config = charts.percentile_table(items)
    st.dataframe(df, hide_index=True, width="stretch", column_config=config)


def _group_bars(row: pd.Series, order: list[str]) -> None:
    _percentile_widget([(g, row.get(score_col(g)), "") for g in order])


def _member_bars(row: pd.Series, group: str, members, fmt_map: dict[str, str]) -> None:
    items = []
    for m in members[group]:
        pct = row.get(member_pct_col(group, m.label))
        val = row.get(member_val_col(group, m.label))
        fmt = fmt_map.get(m.label, "num")
        items.append((m.label, pct, _pct(val) if fmt == "pct" else _num(val)))
    _percentile_widget(items)


# --------------------------------------------------------------- Shooting ---

_NBA_ZONES = {
    "Restricted Area": ("shots_attempts_Restricted_Area", "shots_mades_Restricted_Area"),
    "Paint (Non-RA)": ("shots_attempts_Paint_Non_RA", "shots_mades_Paint_Non_RA"),
    "Mid-Range": ("shots_attempts_Mid_Range", "shots_mades_Mid_Range"),
    "Corner 3": ("shots_attempts_Corner_3", "shots_mades_Corner_3"),
    "Above Break 3": ("shots_attempts_Above_Break_3", "shots_mades_Above_Break_3"),
}
_SC_ZONES = {
    "At the Rim": ("shots_rim_attempts", "shots_rim_mades"),
    "Short Mid-Range / Paint": ("shots_short_midrange_paint_attempts", "shots_short_midrange_paint_mades"),
    "Long Mid-Range": ("shots_long_midrange_attempts", "shots_long_midrange_mades"),
    "Three-Point Zone": ("shots_zone_three_attempts", "shots_zone_three_mades"),
}

_SHOOTING_FMTS = {"eFG%": "pct", "2PT%": "pct", "3PT%": "pct", "FT%": "pct",
                  "Points Per Shot": "num", "FT Rate (FTA/FGA)": "pct",
                  "Points / Game": "num", "Attempts / Game": "num"}

_SHOT_TYPES = ["catchAndShoot", "dribblePullUp", "dunk", "floater", "heave", "hook",
               "layup", "leaner", "lob", "offMove", "postFadeaway", "shakeAndRaise",
               "stepback", "tip"]
_SHOT_TYPE_LABELS = {
    "catchAndShoot": "Catch & Shoot", "dribblePullUp": "Pull-Up", "dunk": "Dunk",
    "floater": "Floater", "heave": "Heave", "hook": "Hook", "layup": "Layup",
    "leaner": "Leaner", "lob": "Lob", "offMove": "Off Move",
    "postFadeaway": "Post Fade", "shakeAndRaise": "Shake & Raise",
    "stepback": "Stepback", "tip": "Tip",
}


def render_shooting_card(row: pd.Series) -> None:
    _header(row, f"{int(row['shots_attempts'])} shot attempts")
    _group_bars(row, SHOOTING_GROUP_ORDER)


def _zone_stats(row: pd.Series, pool: pd.DataFrame, zone_map: dict, color_by: str) -> dict:
    total = sum(row[att] for att, _ in zone_map.values()) or 1
    zones = {}
    for zone, (att_c, made_c) in zone_map.items():
        att, made = row[att_c], row[made_c]
        pool_att, pool_made = pool[att_c].sum(), pool[made_c].sum()
        pool_total = sum(pool[a].sum() for a, _ in zone_map.values()) or 1
        fg = made / att if att else None
        share = att / total
        pool_fg = pool_made / pool_att if pool_att else None
        pool_share = pool_att / pool_total
        if color_by == "FG% vs league":
            delta = None if (fg is None or att < 5) else fg - pool_fg
            line1 = f"{_pct(fg, 0)} FG"
            line2 = f"{int(made)}/{int(att)} · league {_pct(pool_fg, 0)}"
        else:
            delta = None if att < 5 else share - pool_share
            line1 = f"{_pct(share, 0)} of shots"
            line2 = f"{int(att)} att · league {_pct(pool_share, 0)}"
        zones[zone] = {"delta": delta, "line1": line1, "line2": line2}
    return zones


def render_shooting_depth(row: pd.Series, pool: pd.DataFrame, key: str) -> None:
    render_shooting_card(row)

    with st.container(border=True):
        st.subheader("Shot chart")
        color_by = st.segmented_control(
            "Color zones by", ["FG% vs league", "Attempt share vs league"],
            default="FG% vs league", key=f"{key}_zone_color",
        ) or "FG% vs league"
        taxonomy = st.segmented_control(
            "Zones", ["NBA (5 zones)", "SkillCorner (4 zones)"],
            default="NBA (5 zones)", key=f"{key}_zone_tax",
        ) or "NBA (5 zones)"
        zone_map = _NBA_ZONES if taxonomy.startswith("NBA") else _SC_ZONES
        zones = _zone_stats(row, pool, zone_map, color_by)
        scale = 0.15 if color_by == "FG% vs league" else 0.10
        st.plotly_chart(
            charts.court_zone_chart(zones, "nba" if taxonomy.startswith("NBA") else "sc",
                                    delta_scale=scale),
            width="content",
            config={"displayModeBar": False},
            key=f"{key}_shotchart",
        )
        st.caption("Green: above the league average (good) · Red: below (bad) · "
                   "Gray: fewer than 5 attempts in the zone.")

    with st.container(border=True):
        st.subheader("Efficiency")
        _member_bars(row, "Efficiency", SHOOTING_GROUPS, _SHOOTING_FMTS)
        levels = [("Open", "open"), ("Light", "light"), ("Average", "average"),
                  ("Plus", "plus"), ("Blocked", "blocked")]
        st.plotly_chart(charts.labeled_bar(
            [lab for lab, _ in levels],
            [row[f"shots_cl_{k}_points_per_shot"] for _, k in levels],
            counts=[row[f"shots_cl_{k}_attempts"] for _, k in levels],
            title="Points per shot by defender contest level (most open → most contested)",
        ), config={"displayModeBar": False, "responsive": True}, key=f"{key}_contest_pps")
        st.plotly_chart(charts.paired_bar(
            ["Catch & Shoot", "Off the Dribble", "Contested", "Uncontested"],
            {"eFG%": [row["shots_cns_efg_percentage"], row["shots_od_efg_percentage"],
                      row["shots_contested_efg_percentage"], row["shots_uncontested_efg_percentage"]],
             "Share of attempts": [row["shots_cns_attempt_rate"], row["shots_od_attempt_rate"],
                                   row["shots_contested_attempt_rate"], row["shots_uncontested_attempt_rate"]]},
            value_fmt="{:.0%}", title="Shot creation & contest splits",
        ), config={"displayModeBar": False, "responsive": True}, key=f"{key}_creation_splits")
        st.caption(f"Blocked on {_pct(row['shots_blocked_shots'] / row['shots_attempts'])} of attempts "
                   f"(league {_pct(pool['shots_blocked_shots'].sum() / pool['shots_attempts'].sum())}).")

    with st.container(border=True):
        st.subheader("Free throws")
        _member_bars(row, "Free Throws", SHOOTING_GROUPS, _SHOOTING_FMTS)
        st.caption(
            f"Fouled on {_num(row['shots_fouled_on_shot'] / row['games_played'])} shots per game · "
            f"converts {_pct(row['shots_fg_pct_on_fouled_fga'])} of fouled attempts "
            f"(and-one ability, n={int(row['shots_fouled_fga'])})."
        )

    with st.container(border=True):
        st.subheader("Scoring")
        _member_bars(row, "Scoring", SHOOTING_GROUPS, _SHOOTING_FMTS)
        st.plotly_chart(charts.stacked_share_bar(
            {"2PT points": 2 * row["shots_two_mades"],
             "3PT points": 3 * row["shots_three_mades"],
             "FT points": row["shots_ft_mades"]},
            title=f"Where his {int(row['shots_total_points'])} points came from",
        ), config={"displayModeBar": False, "responsive": True}, key=f"{key}_points_breakdown")
        pool_assisted = pool["shots_assisted_shots"].sum() / pool["shots_mades"].sum()
        st.plotly_chart(charts.stacked_share_bar(
            {"Assisted makes": row["shots_assisted_shots"],
             "Self-created makes": row["shots_mades"] - row["shots_assisted_shots"]},
            title=f"Shot creation on makes (league assisted share: {_pct(pool_assisted, 0)})",
        ), config={"displayModeBar": False, "responsive": True}, key=f"{key}_assisted_split")

    with st.container(border=True):
        st.subheader("Volume & shot mix")
        _member_bars(row, "Volume", SHOOTING_GROUPS, _SHOOTING_FMTS)
        st.caption(
            f"3PA rate {_pct(row['shots_three_pa_rate'])} (league {_pct(pool['shots_three_pa_rate'].mean())}) · "
            f"average shot distance {_num(row['shots_avg_shot_distance'], 1)} ft "
            f"(league {_num(pool['shots_avg_shot_distance'].mean(), 1)} ft)."
        )
        top_default = (
            pool[[f"shots_cst_{t}_attempts" for t in _SHOT_TYPES]].sum()
            .sort_values(ascending=False).head(6).index
        )
        default_types = [c.removeprefix("shots_cst_").removesuffix("_attempts") for c in top_default]
        chosen = st.multiselect(
            "Shot types", _SHOT_TYPES, default=default_types,
            format_func=_SHOT_TYPE_LABELS.get, key=f"{key}_shot_types",
        )
        if chosen:
            st.plotly_chart(charts.labeled_bar(
                [_SHOT_TYPE_LABELS[t] for t in chosen],
                [row[f"shots_cst_{t}_attempt_rate"] for t in chosen],
                counts=[row[f"shots_cst_{t}_attempts"] for t in chosen],
                value_fmt="{:.0%}", title="Share of attempts by shot type",
            ), config={"displayModeBar": False, "responsive": True}, key=f"{key}_shot_types_chart")


# --------------------------------------------------------------- Pick & Roll -

_PNR_FMTS = {"Team Points Per Pick": "num", "Individual Points Per Pick": "num",
             "Pick Success Rate": "pct", "Turnover Rate": "pct",
             "Points Per Shot in Picks": "num", "Assist Rate": "pct",
             "Assist Opportunity Rate": "pct", "Assist Opportunity %": "pct",
             "Individual Points in Picks / Game": "num", "2PT% in Picks": "pct",
             "3PT% in Picks": "pct", "FT% in Picks": "pct", "Picks / Game": "num"}

_COVERAGES = {
    "Ball Handler": [("Switch", "switch"), ("Blitz", "blitz"), ("Ice", "ice"),
                     ("Over", "over"), ("Under", "under")],
    "Screener": [("Switch", "switch"), ("Blitz", "blitz"), ("Ice", "ice"),
                 ("Show", "show"), ("Soft (Drop)", "soft")],
}
_LOCATIONS = [("Middle", "middle"), ("Step Up", "stepUp"), ("Wing", "wing")]


def render_pnr_card(row: pd.Series, role: str) -> None:
    p = ROLE_PREFIX[role]
    _header(row, f"{int(row[f'{p}total_picks'])} picks as {role.lower()}")
    _group_bars(row, PNR_GROUP_ORDER)


def render_pnr_depth(row: pd.Series, role: str, pool: pd.DataFrame, key: str) -> None:
    p = ROLE_PREFIX[role]
    groups = pnr_groups(role)
    render_pnr_card(row, role)

    with st.container(border=True):
        st.subheader("Performance vs defensive coverage")
        # Team = his own scoring plus points his teammates scored off his
        # assists (the dataset's ppp). Individual = his own scoring only.
        # These can tell very different stories for a pass-first player, so
        # both are offered rather than picking one -- see the Efficiency
        # depth table below for the season-wide, FT-inclusive version of
        # this same split.
        metric = st.segmented_control(
            "Metric", ["Team points per pick", "Individual points per pick"],
            default="Team points per pick", key=f"{key}_cov_metric",
        ) or "Team points per pick"
        covs = _COVERAGES[role]
        if metric == "Team points per pick":
            values = [row[f"{p}ppp_vs_{k}"] for _, k in covs]
        else:
            # Free throws aren't tracked split by coverage type, so this is
            # made-shot points only (2*2PT makes + 3*3PT makes) -- flagged
            # in the caption below rather than silently presented as complete.
            values = [
                (2 * row[f"{p}score_2pt_vs_{k}"] + 3 * row[f"{p}score_3pt_vs_{k}"])
                / row[f"{p}picks_vs_{k}"] if row[f"{p}picks_vs_{k}"] else None
                for _, k in covs
            ]
        st.plotly_chart(charts.labeled_bar(
            [lab for lab, _ in covs], values,
            counts=[row[f"{p}picks_vs_{k}"] for _, k in covs],
            value_fmt="{:.2f}",
            title=f"{metric} by how the defense played the screen",
        ), config={"displayModeBar": False, "responsive": True}, key=f"{key}_coverage")
        st.caption("Gray bars: fewer than 10 picks against that coverage — read as anecdote, not signal.")
        if metric == "Individual points per pick":
            st.caption("Excludes free throws — those aren't tracked split by coverage type.")

    with st.container(border=True):
        st.subheader("Screen location")
        st.plotly_chart(charts.stacked_share_bar(
            {lab: row[f"{p}pick_rate_at_{k}"] for lab, k in _LOCATIONS},
            title="Where his screens happen",
        ), config={"displayModeBar": False, "responsive": True}, key=f"{key}_screen_loc_stack")
        st.plotly_chart(charts.labeled_bar(
            [lab for lab, _ in _LOCATIONS],
            [row[f"{p}ppp_at_{k}"] for _, k in _LOCATIONS],
            counts=[row[f"{p}picks_at_{k}"] for _, k in _LOCATIONS],
            title="Team points per pick by screen location",
        ), config={"displayModeBar": False, "responsive": True}, key=f"{key}_screen_loc_ppp")

    with st.container(border=True):
        st.subheader("Playmaking out of the pick")
        if role == "Ball Handler":
            st.caption("His own assists out of the pick — passes that led directly to a "
                       "teammate scoring (often the screener, see below), not assists he "
                       "receives.")
        else:
            st.caption("His own assists out of the pick — passes *he* throws after catching "
                       "the ball off the screen (e.g. a short-roll or pop), not assists the "
                       "ball handler gets for passing to him.")
        _member_bars(row, "Playmaking", groups, _PNR_FMTS)
        if role == "Ball Handler":
            st.plotly_chart(charts.stacked_share_bar(
                {"To the screener": row[f"{p}assist_to_screener_pct"],
                 "To others": row[f"{p}assist_to_other_pct"]},
                title="Who his pick assists go to",
            ), config={"displayModeBar": False, "responsive": True}, key=f"{key}_assist_to")
        st.plotly_chart(charts.stacked_share_bar(
            {"2PT assists": row[f"{p}assist_2pt_pct"],
             "3PT assists": row[f"{p}assist_3pt_pct"]},
            title="What his pick assists create",
        ), config={"displayModeBar": False, "responsive": True}, key=f"{key}_assist_types")

    with st.container(border=True):
        st.subheader("Shooting out of the pick")
        if role == "Ball Handler":
            st.caption("His own shooting — shots he takes himself out of the pick, not shots "
                       "his passes set up for teammates.")
        else:
            st.caption("His own shooting — shots he takes after the screen (e.g. rolling to "
                       "the rim or popping for a jumper), not the ball handler's shots.")
        _member_bars(row, "Shooting", groups, _PNR_FMTS)
        st.plotly_chart(charts.stacked_share_bar(
            {"2PT attempts": row[f"{p}shot_rate_2pt"],
             "3PT attempts": row[f"{p}shot_rate_3pt"]},
            title="Shot mix out of picks",
        ), config={"displayModeBar": False, "responsive": True}, key=f"{key}_shot_mix")
