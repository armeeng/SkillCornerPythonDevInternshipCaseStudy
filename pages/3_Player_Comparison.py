import streamlit as st

from core.loader import load_merged
from core.profiles import (
    render_pnr_card, render_pnr_depth, render_shooting_card, render_shooting_depth,
)
from core.scores import ROLE_PREFIX, pnr_scores, shooting_scores
from core.telemetry import log_change_once, log_page_view_once

st.title("Player Comparison")
st.caption(
    "Pick any players and choose a view per player. Every score is a percentile "
    "against the full league -- the same number whether or not a player shows up "
    "elsewhere in a filtered table."
)

log_page_view_once("Player Comparison")

df = load_merged()
options = df.sort_values("player_name")["player_id"].tolist()
labels = dict(zip(df["player_id"], df["player_name"] + " — " + df["team_name"].fillna("?")))
chosen = st.multiselect("Players", options, format_func=labels.get)

if not chosen:
    st.info("Select players above to compare.")
    st.stop()

log_change_once("comparison_set", "comparison_view", "Player Comparison",
                player_ids=sorted(chosen), player_names=sorted(labels[pid] for pid in chosen),
                player_count=len(chosen))

shooting = shooting_scores()
pnr = {r: pnr_scores(r) for r in ROLE_PREFIX}

VIEWS = ["Shooting — Card", "Shooting — Depth", "Pick & Roll — Card", "Pick & Roll — Depth"]
ROLES = list(ROLE_PREFIX)

# Pass 1: a compact per-player selector, safe inside fixed-width cards since
# each is just two small controls. Kept separate from Pass 2's rendering so
# a "Depth" choice (many charts) never ends up squeezed into the same
# column width as this selector strip -- that column-squeeze was the actual
# cause of unreadable axes/labels before.
st.subheader("Views")
view_of: dict[int, str] = {}
role_of: dict[int, str] = {}
with st.container(horizontal=True):
    for pid in chosen:
        with st.container(border=True, width=240):
            st.markdown(f"**{labels[pid]}**")
            view_of[pid] = st.segmented_control(
                "View", VIEWS, default=VIEWS[0], key=f"cmp_view_{pid}",
                label_visibility="collapsed",
            ) or VIEWS[0]
            if view_of[pid].startswith("Pick & Roll"):
                role_of[pid] = st.segmented_control(
                    "Role", ROLES, default=ROLES[0], key=f"cmp_role_{pid}",
                    label_visibility="collapsed",
                ) or ROLES[0]

st.subheader("Comparison")


def _render(pid: int, view: str, role: str | None) -> None:
    if view.startswith("Shooting"):
        match = shooting[shooting["player_id"] == pid]
        if match.empty:
            st.info(f"{labels[pid]}: no shot data tracked this season.")
            return
        row = match.iloc[0]
        if view.endswith("Card"):
            render_shooting_card(row)
        else:
            render_shooting_depth(row, shooting, key=f"cmp_shoot_{pid}")
    else:
        match = pnr[role][pnr[role]["player_id"] == pid]
        if match.empty:
            st.info(f"{labels[pid]}: no pick-and-roll data tracked this season.")
            return
        row = match.iloc[0]
        if view.endswith("Card"):
            render_pnr_card(row, role)
        else:
            render_pnr_depth(row, role, pnr[role], key=f"cmp_pnr_{pid}_{role}")


card_players = [pid for pid in chosen if view_of[pid].endswith("Card")]
depth_players = [pid for pid in chosen if view_of[pid].endswith("Depth")]

# Cards are compact (a header + one small table) -- safe side by side in a
# wrapping row. Depth views are chart-heavy -- each always gets the full
# page width, stacked vertically, never squeezed into a column.
if card_players:
    with st.container(horizontal=True):
        for pid in card_players:
            with st.container(border=True, width=320):
                _render(pid, view_of[pid], role_of.get(pid))

# Side by side in pairs of 2 -- each column still gets real width (roughly
# half the page) instead of being squeezed one per column across the whole
# row, which is what caused unreadable/clipped charts before. A leftover
# odd player gets the full width rather than sharing a row with an empty
# column.
for i in range(0, len(depth_players), 2):
    pair = depth_players[i:i + 2]
    if len(pair) == 2:
        cols = st.columns(2, gap="medium")
        for col, pid in zip(cols, pair):
            with col, st.container(border=True):
                _render(pid, view_of[pid], role_of.get(pid))
    else:
        with st.container(border=True):
            _render(pair[0], view_of[pair[0]], role_of.get(pair[0]))
