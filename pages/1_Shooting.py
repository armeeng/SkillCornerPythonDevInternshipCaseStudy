import streamlit as st

from core.filters import page_filters
from core.profiles import render_shooting_depth
from core.scores import SHOOTING_GROUP_ORDER, score_col, shooting_scores
from core.telemetry import log_change_once, log_page_view_once

st.title("Shooting")

QUERY_KEY = "player"

log_page_view_once("Shooting")

res = shooting_scores()

_raw_selected = st.query_params.get(QUERY_KEY)
selected_id = int(_raw_selected) if _raw_selected is not None else None

if selected_id is not None:
    if st.button("← Back to overview"):
        st.query_params.pop(QUERY_KEY, None)
        st.rerun()
    match = res[res["player_id"] == selected_id]
    if match.empty:
        st.warning("Player not found in the current dataset.")
    else:
        log_change_once("shooting_player", "player_view", "Shooting",
                        player_id=int(selected_id), player_name=match.iloc[0]["player_name"])
        render_shooting_depth(match.iloc[0], res, key=f"shoot_{selected_id}")
else:
    display = res[["player_id", "player_name", "team_name"]].rename(
        columns={"player_name": "Player", "team_name": "Team"}
    )
    display["Games"] = res["games_played"].astype(int)
    display["Attempts/Gm"] = (res["shots_attempts"] / res["games_played"]).round(1)
    for g in SHOOTING_GROUP_ORDER:
        display[g] = res[score_col(g)].round(0)
    # A real link (LinkColumn), not a row-selection checkbox -- clicking it
    # is an unambiguous "go to this player" action, not a state toggle that
    # happens to also navigate.
    display["Open"] = "?" + QUERY_KEY + "=" + display["player_id"].astype(str)

    numeric_cols = {"Games": "Games", "Attempts/Gm": "Attempts/Gm"} | {g: g for g in SHOOTING_GROUP_ORDER}
    view, active_filters = page_filters(display, numeric_cols, key_prefix="shooting")
    view = view.sort_values("Overall", ascending=False)
    if active_filters["search"] or active_filters["teams"] or active_filters["ranges"]:
        log_change_once("shooting_filters", "filter_use", "Shooting", **active_filters)

    st.caption(
        f"{len(view)} of {len(display)} players with shot data. Every score is a percentile "
        "against the full league -- filtering only changes which rows are visible. "
        "Click **Open →** on a row for that player's depth view."
    )
    if view.empty:
        st.info("No players match these filters.")
    else:
        # Explicit, compact widths on every column -- ProgressColumn defaults
        # to sizing itself generously, and with 4+ of them plus Player/Team,
        # the table's natural width ran past the viewport and forced a
        # horizontal scrollbar. Fixed pixel widths don't adapt to the
        # viewer's actual window size, so these are sized to fit even a
        # modest ~950px-wide browser window, not just a maximized monitor.
        col_config = {
            "player_id": None,
            "Open": st.column_config.LinkColumn("Open", display_text="Open →", width="small"),
            "Player": st.column_config.TextColumn("Player", width=170),
            "Team": st.column_config.TextColumn("Team", width=140),
            "Games": st.column_config.NumberColumn("Games", width=60),
            "Attempts/Gm": st.column_config.NumberColumn("Attempts/Gm", width=80),
        }
        for g in SHOOTING_GROUP_ORDER:
            col_config[g] = st.column_config.ProgressColumn(
                g, min_value=0, max_value=100, format="%.0f", width=70
            )
        # Height sized to the actual row count (header + rows), capped so the
        # full unfiltered list still scrolls instead of growing huge --
        # without this, a filter that narrows to 2 players still rendered a
        # fixed 600px table full of empty trailing rows.
        row_height = min(600, 38 + 35 * len(view) + 3)
        st.dataframe(
            view, hide_index=True, width="stretch", height=row_height,
            column_config=col_config,
            column_order=["Open", "Player", "Team", "Games", "Attempts/Gm",
                          *SHOOTING_GROUP_ORDER],
            key="shooting_table",
        )
