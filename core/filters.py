"""On-page filters: search, team, and dynamic numeric range filters.

Rendered directly in the page body (not the sidebar), so filtering stays
next to the table it scopes. These are pure display filters -- they narrow
which rows show in a table and never change a score (see core/scores.py).

Each numeric filter is a single dual-handle range slider, but with a
minimum gap enforced between the two handles: dragging one handle into the
other lets them collide, and once they're stacked the covered handle
becomes impossible to grab and drag back out. Before each render, if the
stored value has collapsed below the minimum gap, it's pulled back apart --
so the handles spring back rather than letting the user lose one underneath
the other.
"""
import pandas as pd
import streamlit as st


def _slider_bounds(series: pd.Series) -> tuple:
    lo, hi = series.min(), series.max()
    if hi <= lo:
        hi = lo + 1
    is_intlike = (series.dropna() % 1 == 0).all()
    if is_intlike:
        return int(lo), int(hi)
    return round(float(lo), 1), round(float(hi), 1)


def _min_gap(lo, hi, step):
    gap = max(step, (hi - lo) * 0.05)
    return max(step, round(gap)) if isinstance(lo, int) else round(gap, 2)


def _enforce_gap(key: str, lo, hi, gap) -> None:
    """If the slider's stored range has collapsed to less than `gap`, pull
    the handles back apart before the widget renders this run. Must run
    before st.slider(key=...) is called -- Streamlit only allows writing
    to a widget's session_state key up until that widget is instantiated.
    """
    if key not in st.session_state:
        return
    cur_lo, cur_hi = st.session_state[key]
    if cur_hi - cur_lo >= gap:
        return
    # First try pulling the low handle back down, away from the high one.
    new_lo = max(lo, cur_hi - gap)
    new_hi = cur_hi
    # If the high handle was itself too close to the floor for that to
    # reach the gap, push the high handle up instead.
    if new_hi - new_lo < gap:
        new_hi = min(hi, new_lo + gap)
    st.session_state[key] = (new_lo, new_hi)


def page_filters(df: pd.DataFrame, numeric_cols: dict[str, str], key_prefix: str,
                  name_col: str = "Player", team_col: str = "Team"
                  ) -> tuple[pd.DataFrame, dict]:
    """Renders search + team + a range slider for every numeric column, and
    returns (filtered dataframe, active-filter summary). numeric_cols maps
    a display label (e.g. "Games") to the underlying dataframe column to
    filter on. Expects df to already use its final display column names
    (name_col/team_col), since that's what both calling pages build before
    filtering.

    The active-filter summary -- {"search": bool, "teams": [...],
    "ranges": [label, ...]} -- exists for the Admin page's engagement log;
    it costs nothing extra since the same values are already computed here
    to do the filtering.
    """
    with st.container(border=True):
        with st.container(horizontal=True):
            search = st.text_input(
                "Search players", placeholder="Search players by name",
                icon=":material/search:", key=f"{key_prefix}_search",
            )
            teams = st.multiselect(
                "Teams", sorted(df[team_col].dropna().unique()),
                placeholder="Filter by team", key=f"{key_prefix}_teams",
            )
        ranges: dict[str, tuple] = {}
        with st.container(horizontal=True):
            for label, col in numeric_cols.items():
                lo, hi = _slider_bounds(df[col])
                step = 1 if isinstance(lo, int) else 0.1
                key = f"{key_prefix}_range_{col}"
                gap = _min_gap(lo, hi, step)
                _enforce_gap(key, lo, hi, gap)
                with st.container(width=220):
                    # Only pass an explicit default on first render -- once
                    # the key exists in session_state (including after
                    # _enforce_gap writes to it), also passing `value=`
                    # triggers a Streamlit warning about the two
                    # conflicting sources of truth.
                    slider_kwargs = dict(min_value=lo, max_value=hi, step=step, key=key)
                    if key not in st.session_state:
                        slider_kwargs["value"] = (lo, hi)
                    ranges[col] = st.slider(label, **slider_kwargs)

    out = df
    if search:
        out = out[out[name_col].str.contains(search, case=False, na=False)]
    if teams:
        out = out[out[team_col].isin(teams)]
    active_ranges = []
    for col, (lo, hi) in ranges.items():
        orig_lo, orig_hi = _slider_bounds(df[col])
        if (lo, hi) != (orig_lo, orig_hi):
            active_ranges.append(col)
        out = out[(out[col] >= lo) & (out[col] <= hi)]
    active = {"search": bool(search), "teams": list(teams), "ranges": active_ranges}
    return out, active
