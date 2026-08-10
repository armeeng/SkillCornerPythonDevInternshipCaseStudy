from urllib.parse import quote

import streamlit as st

from core.filters import page_filters
from core.profiles import render_pnr_depth
from core.scores import PNR_GROUP_ORDER, ROLE_PREFIX, pnr_scores, score_col
from core.telemetry import log_change_once, log_page_view_once

st.title("Pick & Roll")

PLAYER_KEY = "player"
ROLE_KEY = "role"

log_page_view_once("Pick & Roll")

role = st.segmented_control("Role", list(ROLE_PREFIX), default="Ball Handler", key="pnr_role") \
    or "Ball Handler"
prefix = ROLE_PREFIX[role]

res = pnr_scores(role)

_raw_selected = st.query_params.get(PLAYER_KEY)
selected_id = int(_raw_selected) if _raw_selected is not None else None
# The depth view uses whatever role was showing when the row's Open link
# was clicked -- not necessarily today's Role toggle above, in case that
# session state didn't carry over.
depth_role = st.query_params.get(ROLE_KEY) or role

if selected_id is not None:
    if st.button("← Back to overview"):
        st.query_params.pop(PLAYER_KEY, None)
        st.query_params.pop(ROLE_KEY, None)
        st.rerun()
    depth_res = pnr_scores(depth_role) if depth_role != role else res
    match = depth_res[depth_res["player_id"] == selected_id]
    if match.empty:
        st.warning("Player not found in the current dataset.")
    else:
        log_change_once("pnr_player", "player_view", "Pick & Roll",
                        player_id=int(selected_id), player_name=match.iloc[0]["player_name"],
                        role=depth_role)
        render_pnr_depth(match.iloc[0], depth_role, depth_res,
                         key=f"pnr_{depth_role}_{selected_id}")
else:
    display = res[["player_id", "player_name", "team_name"]].rename(
        columns={"player_name": "Player", "team_name": "Team"}
    )
    display["Games"] = res["games_played"].astype(int)
    display["Picks/Gm"] = (res[f"{prefix}total_picks"] / res["games_played"]).round(1)
    for g in PNR_GROUP_ORDER:
        display[g] = res[score_col(g)].round(0)
    # A real link (LinkColumn), not a row-selection checkbox -- clicking it
    # is an unambiguous "go to this player" action, not a state toggle that
    # happens to also navigate. Role travels with it so the depth view shows
    # the same role this row was scored under.
    display["Open"] = ("?" + PLAYER_KEY + "=" + display["player_id"].astype(str)
                        + "&" + ROLE_KEY + "=" + quote(role))

    numeric_cols = {"Games": "Games", "Picks/Gm": "Picks/Gm"} | {g: g for g in PNR_GROUP_ORDER}
    view, active_filters = page_filters(display, numeric_cols, key_prefix=f"pnr_{role}")
    view = view.sort_values("Overall", ascending=False)
    if active_filters["search"] or active_filters["teams"] or active_filters["ranges"]:
        log_change_once(f"pnr_{role}_filters", "filter_use", "Pick & Roll",
                        role=role, **active_filters)

    st.caption(
        f"{len(view)} of {len(display)} {role.lower()}s with pick-and-roll data. Every score "
        "is a percentile against the full league -- filtering only changes which rows are "
        "visible. Click **Open →** on a row for that player's depth view."
    )
    if view.empty:
        st.info("No players match these filters.")
    else:
        # Explicit, compact widths on every column -- see the Shooting page
        # for why (6 ProgressColumns here, so the overflow was even worse).
        col_config = {
            "player_id": None,
            "Open": st.column_config.LinkColumn("Open", display_text="Open →", width="small"),
            "Player": st.column_config.TextColumn("Player", width=170),
            "Team": st.column_config.TextColumn("Team", width=140),
            "Games": st.column_config.NumberColumn("Games", width=60),
            "Picks/Gm": st.column_config.NumberColumn("Picks/Gm", width=80),
        }
        for g in PNR_GROUP_ORDER:
            col_config[g] = st.column_config.ProgressColumn(
                g, min_value=0, max_value=100, format="%.0f", width=70
            )
        row_height = min(600, 38 + 35 * len(view) + 3)
        st.dataframe(
            view, hide_index=True, width="stretch", height=row_height,
            column_config=col_config,
            column_order=["Open", "Player", "Team", "Games", "Picks/Gm", *PNR_GROUP_ORDER],
            key=f"pnr_table_{role}",
        )
