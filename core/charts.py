"""Reusable plotly chart builders.

Visual language (single source of truth for every chart in the app):
- Sequential/magnitude marks use one blue; categorical parts use the
  fixed slot order blue, orange, aqua, yellow -- never cycled or
  auto-generated hues.
- "vs pool average" encodings use the diverging green <-> gray <-> red
  scale (green = good, red = bad), never a rainbow.
- Low-sample slices are greyed out with their n shown, so a 100% rate
  on 2 attempts can never masquerade as signal.
- Text always wears ink colors, never the series color.
"""
import math

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

FONT = 'system-ui, -apple-system, "Segoe UI", sans-serif'
INK = "#0b0b0b"
INK2 = "#52514e"
MUTED = "#898781"
GRID = "#e1e0d9"
TRACK = "#f0efec"

BLUE = "#2a78d6"
ORANGE = "#eb6834"
AQUA = "#1baf7a"
YELLOW = "#eda100"
RED = "#e34948"
GREEN = "#1e9e56"
SERIES = [BLUE, ORANGE, AQUA, YELLOW]

DIVERGING_LOW = RED       # below pool average (bad)
DIVERGING_MID = "#f0efec"
DIVERGING_HIGH = GREEN    # above pool average (good)

LOW_SAMPLE_FILL = "#e1e0d9"


def _base_layout(fig: go.Figure, height: int, title: str | None = None) -> go.Figure:
    # Omit the "title" key entirely when there's no title, rather than
    # passing title=None -- passing an explicit null renders the literal
    # text "undefined" above the plot in this Plotly.js build.
    layout_kwargs = dict(
        template=None,
        height=height,
        font=dict(family=FONT, size=12, color=INK2),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        margin=dict(l=8, r=8, t=36 if title else 8, b=8),
        showlegend=False,
    )
    if title:
        layout_kwargs["title"] = dict(text=title, font=dict(size=14, color=INK))
    fig.update_layout(**layout_kwargs)
    # automargin lets Plotly grow the margin to fit whatever tick labels
    # actually need (long category names, multi-line text) instead of the
    # fixed 8px above clipping them at the container edge -- this was
    # cutting off every bar chart's x-axis category labels.
    fig.update_xaxes(gridcolor=GRID, zerolinecolor=GRID, tickfont=dict(color=MUTED),
                     automargin=True)
    fig.update_yaxes(gridcolor=GRID, zerolinecolor=GRID, tickfont=dict(color=MUTED),
                     automargin=True)
    return fig


def _lerp_hex(c1: str, c2: str, t: float) -> str:
    a = [int(c1[i:i + 2], 16) for i in (1, 3, 5)]
    b = [int(c2[i:i + 2], 16) for i in (1, 3, 5)]
    return "#" + "".join(f"{round(x + (y - x) * t):02x}" for x, y in zip(a, b))


def diverging_color(delta: float, scale: float) -> str:
    """Map a vs-pool-average delta to the diverging scale. `scale` is the
    |delta| that saturates the color; capped so text on the fill stays
    readable."""
    if delta is None or (isinstance(delta, float) and math.isnan(delta)):
        return TRACK
    t = max(-1.0, min(1.0, delta / scale))
    if t >= 0:
        return _lerp_hex(DIVERGING_MID, DIVERGING_HIGH, t * 0.75)
    return _lerp_hex(DIVERGING_MID, DIVERGING_LOW, -t * 0.75)


def percentile_table(items: list[tuple[str, float | None, str]]) -> tuple[pd.DataFrame, dict]:
    """A (dataframe, column_config) pair for a labeled 0-100 percentile
    list, rendered with st.dataframe(df, column_config=config, ...).

    items: (label, percentile or None, value_text). A native table with
    ProgressColumn reflows correctly at any container width -- unlike a
    hand-positioned Plotly annotation, its text can never be clipped by
    a narrow column, which is what was cutting off labels before.
    None percentile renders an empty bar. The Value column is included
    only if at least one item has one (group-score tables pass "" for
    every item since a composite has no single value -- showing a Value
    column of all-dashes there would read as "insufficient sample" for
    every row, which is wrong). When shown, "--" marks a missing value,
    visually distinct from a genuine 0th percentile.
    """
    def _missing(pct):
        return pct is None or (isinstance(pct, float) and math.isnan(pct))

    show_value = any(val for _, _, val in items)
    rows = []
    for label, pct, val in items:
        row = {"Metric": label, "Percentile": pct}
        if show_value:
            row["Value"] = "—" if _missing(pct) or not val else val
        rows.append(row)
    df = pd.DataFrame(rows)
    config = {
        "Percentile": st.column_config.ProgressColumn(
            "Percentile", min_value=0, max_value=100, format="%.0f"
        ),
    }
    return df, config


def labeled_bar(categories: list[str], values: list[float], counts: list[float] | None = None,
                low_n: int = 10, value_fmt: str = "{:.2f}", title: str | None = None,
                ref: tuple[float, str] | None = None, height: int = 260) -> go.Figure:
    """Vertical bars, one metric across categories. Slices whose sample
    count is under `low_n` are greyed with their n displayed, and bars
    with no data render as an empty slot rather than a zero."""
    colors, texts = [], []
    for i, v in enumerate(values):
        n = counts[i] if counts is not None else None
        missing = v is None or (isinstance(v, float) and math.isnan(v))
        low = n is not None and (n or 0) < low_n
        colors.append(LOW_SAMPLE_FILL if (low or missing) else BLUE)
        label = "—" if missing else value_fmt.format(v)
        if n is not None:
            label += f"<br><span style='color:{MUTED};font-size:10px'>n={int(n or 0)}</span>"
        texts.append(label)
    fig = go.Figure(go.Bar(
        x=categories,
        y=[0 if (v is None or (isinstance(v, float) and math.isnan(v))) else v for v in values],
        marker=dict(color=colors, cornerradius=4),
        text=texts, textposition="outside", textfont=dict(size=11, color=INK),
        cliponaxis=False,  # outside text (value + "n=" line) must not be cut by the axis box
        hovertemplate="%{x}: %{text}<extra></extra>",
    ))
    if ref is not None:
        fig.add_hline(y=ref[0], line=dict(color=MUTED, width=1, dash="dot"),
                      annotation_text=ref[1], annotation_font=dict(size=10, color=MUTED))
    # Explicit headroom (not just rangemode="tozero") so the two-line outside
    # label always has room above the tallest bar, regardless of chart width.
    numeric = [v for v in values if v is not None and not (isinstance(v, float) and math.isnan(v))]
    top = max(numeric + [0]) if numeric else 1
    fig.update_yaxes(range=[0, top * 1.35 if top > 0 else 1])
    fig.update_layout(uniformtext_minsize=9)
    return _base_layout(fig, height, title)


def stacked_share_bar(parts: dict[str, float], title: str | None = None,
                      value_fmt: str = "{:.0%}", normalize: bool = True,
                      height: int = 120) -> go.Figure:
    """One horizontal stacked bar for part-to-whole. Fixed slot colors,
    2px surface gaps between segments, direct labels."""
    total = sum(v for v in parts.values() if v and not math.isnan(v)) or 1.0
    fig = go.Figure()
    for i, (label, value) in enumerate(parts.items()):
        v = 0 if value is None or (isinstance(value, float) and math.isnan(value)) else value
        share = v / total if normalize else v
        fig.add_bar(
            y=[""], x=[share], orientation="h", name=label,
            marker=dict(color=SERIES[i % len(SERIES)], cornerradius=2,
                        line=dict(color="#ffffff", width=2)),
            text=f"{label}<br>{value_fmt.format(share if normalize else v)}" if share > 0.10 else "",
            textposition="inside", insidetextanchor="middle", textangle=0,
            # constraintext (default "both") shrinks/hides text that doesn't
            # fit rather than drawing it -- without a fixed textangle, Plotly
            # falls back to rotating narrow-segment text 90 degrees instead,
            # which is what was making the "Wing" segment unreadable.
            textfont=dict(size=11, color="#ffffff"),
            hovertemplate=f"{label}: {value_fmt.format(share if normalize else v)}<extra></extra>",
        )
    fig.update_layout(barmode="stack", showlegend=True,
                      legend=dict(orientation="h", y=-0.35, x=0.5, xanchor="center",
                                  font=dict(size=11, color=INK2)))
    # Fixed [0,1] range always -- even when normalize=False, so parts that
    # don't add up to a full pick/possession (see the picks-end chart) show
    # their true share with visible empty space, instead of auto-scaling to
    # look artificially full.
    fig.update_xaxes(visible=False, range=[0, 1])
    fig.update_yaxes(visible=False)
    # The legend sits below the plot area (y=-0.35), so it needs its own
    # margin -- without this it gets cut off at the container edge.
    fig = _base_layout(fig, height, title)
    fig.update_layout(showlegend=True, margin=dict(l=8, r=8, t=36 if title else 8, b=44))
    return fig


def paired_bar(categories: list[str], series: dict[str, list[float]],
               value_fmt: str = "{:.2f}", title: str | None = None,
               height: int = 260) -> go.Figure:
    """Grouped bars for 2-4 named series; fixed slot colors + legend."""
    fig = go.Figure()
    all_values: list[float] = []
    for i, (name, values) in enumerate(series.items()):
        all_values += [v for v in values if v is not None and not (isinstance(v, float) and math.isnan(v))]
        fig.add_bar(
            x=categories, y=values, name=name,
            marker=dict(color=SERIES[i % len(SERIES)], cornerradius=4),
            text=[("—" if v is None or (isinstance(v, float) and math.isnan(v))
                   else value_fmt.format(v)) for v in values],
            textposition="outside", textfont=dict(size=11, color=INK),
            cliponaxis=False,
            hovertemplate=f"{name} · %{{x}}: %{{text}}<extra></extra>",
        )
    fig.update_layout(barmode="group", showlegend=True,
                      legend=dict(orientation="h", y=-0.32, x=0.5, xanchor="center",
                                  font=dict(size=11, color=INK2)))
    top = max(all_values + [0]) if all_values else 1
    fig.update_yaxes(range=[0, top * 1.3 if top > 0 else 1])
    fig = _base_layout(fig, height, title)
    # Legend sits below the plot (like stacked_share_bar), not above it next
    # to the title -- an above-plot legend could collide with the title text
    # once the chart is squeezed to half width in the comparison page.
    # `b` is a floor: automargin still grows it further for long x-axis
    # category labels (e.g. "Catch & Shoot", "Off the Dribble").
    fig.update_layout(showlegend=True, margin=dict(t=36 if title else 8, b=64))
    return fig


# --- Half-court shot chart ---------------------------------------------------
# Stylized FIBA half court in feet, hoop at the origin, baseline at y=-5.25.
_BASELINE = -5.25
_HALF_W = 24.6          # sideline at +/- 7.5m
_TOP = 31.0
_RA_R = 4.0
_PAINT_HALF_W = 8.05    # FIBA paint 4.9m wide
_PAINT_TOP = 13.75      # 5.8m deep from baseline
_ARC_R = 22.15          # 6.75m
_CORNER_X = 21.65       # 6.6m
_CORNER_TOP = math.sqrt(_ARC_R**2 - _CORNER_X**2)  # where corner line meets arc


def _arc_points(r: float, a0: float, a1: float, n: int = 40) -> list[tuple[float, float]]:
    return [(r * math.cos(a0 + (a1 - a0) * i / n), r * math.sin(a0 + (a1 - a0) * i / n))
            for i in range(n + 1)]


def _path(points: list[tuple[float, float]]) -> str:
    return "M " + " L ".join(f"{x:.2f},{y:.2f}" for x, y in points) + " Z"


def _inside_arc_path() -> str:
    a0 = math.atan2(_CORNER_TOP, _CORNER_X)
    a1 = math.pi - a0
    pts = [(_CORNER_X, _BASELINE), (_CORNER_X, _CORNER_TOP)]
    pts += _arc_points(_ARC_R, a0, a1)
    pts += [(-_CORNER_X, _CORNER_TOP), (-_CORNER_X, _BASELINE)]
    return _path(pts)


def _ra_path() -> str:
    pts = [(_RA_R, _BASELINE)] + _arc_points(_RA_R, 0, math.pi) + [(-_RA_R, _BASELINE)]
    return _path(pts)


# zone key -> (fill path(s), label position)
_NBA_ZONE_GEOMETRY: dict[str, tuple[list[str], tuple[float, float]]] = {
    # painted in insertion order; later zones overdraw earlier ones
    "Above Break 3": ([_path([(-_HALF_W, _BASELINE), (_HALF_W, _BASELINE),
                              (_HALF_W, _TOP), (-_HALF_W, _TOP)])], (0, 26.5)),
    "Corner 3": ([_path([(_CORNER_X, _BASELINE), (_HALF_W, _BASELINE),
                         (_HALF_W, _CORNER_TOP), (_CORNER_X, _CORNER_TOP)]),
                  _path([(-_CORNER_X, _BASELINE), (-_HALF_W, _BASELINE),
                         (-_HALF_W, _CORNER_TOP), (-_CORNER_X, _CORNER_TOP)])], (23.1, 1.6)),
    "Mid-Range": ([_inside_arc_path()], (0, 17.5)),
    "Paint (Non-RA)": ([_path([(-_PAINT_HALF_W, _BASELINE), (_PAINT_HALF_W, _BASELINE),
                               (_PAINT_HALF_W, _PAINT_TOP), (-_PAINT_HALF_W, _PAINT_TOP)])], (0, 9.5)),
    "Restricted Area": ([_ra_path()], (0, 1.6)),
}

_SC_ZONE_GEOMETRY: dict[str, tuple[list[str], tuple[float, float]]] = {
    "Three-Point Zone": (_NBA_ZONE_GEOMETRY["Above Break 3"][0], (0, 26.5)),
    "Long Mid-Range": ([_inside_arc_path()], (0, 17.5)),
    "Short Mid-Range / Paint": (_NBA_ZONE_GEOMETRY["Paint (Non-RA)"][0], (0, 9.5)),
    "At the Rim": ([_ra_path()], (0, 1.2)),
}


def court_zone_chart(zones: dict[str, dict], taxonomy: str = "nba",
                     delta_scale: float = 0.10, title: str | None = None) -> go.Figure:
    """Half-court zone map. zones: {zone_name: {"delta": vs-pool diff (colors
    the zone), "line1": str, "line2": str}} keyed to match the taxonomy's
    zone names ('nba' or 'sc'). Zones missing from `zones` render as track
    gray."""
    geometry = _NBA_ZONE_GEOMETRY if taxonomy == "nba" else _SC_ZONE_GEOMETRY
    fig = go.Figure()
    shapes = []
    for zone_name, (paths, _) in geometry.items():
        info = zones.get(zone_name, {})
        color = diverging_color(info.get("delta"), delta_scale)
        # White separators read fine on the green/red fills, but disappear
        # against the near-white gray of a low-sample zone -- making the
        # whole chart look like a blank court instead of "every zone is
        # low-sample". Use a visible border there instead.
        border = "#ffffff" if info.get("delta") is not None else MUTED
        for p in paths:
            shapes.append(dict(type="path", path=p, fillcolor=color,
                               line=dict(color=border, width=2)))
    # court lines on top of fills
    outline = dict(color=MUTED, width=1.5)
    shapes += [
        dict(type="path", path=_inside_arc_path(), fillcolor="rgba(0,0,0,0)", line=outline),
        dict(type="rect", x0=-_PAINT_HALF_W, y0=_BASELINE, x1=_PAINT_HALF_W, y1=_PAINT_TOP,
             fillcolor="rgba(0,0,0,0)", line=outline),
        dict(type="circle", x0=-0.75, y0=-0.75, x1=0.75, y1=0.75, line=dict(color=INK2, width=2)),
        dict(type="line", x0=-3, y0=-1.25, x1=3, y1=-1.25, line=dict(color=INK2, width=2.5)),
        dict(type="rect", x0=-_HALF_W, y0=_BASELINE, x1=_HALF_W, y1=_TOP, line=outline,
             fillcolor="rgba(0,0,0,0)"),
    ]
    fig.update_layout(shapes=shapes)
    for zone_name, (_, (lx, ly)) in geometry.items():
        info = zones.get(zone_name)
        if not info:
            continue
        label_positions = [(lx, ly)] if lx == 0 else [(lx, ly), (-lx, ly)]
        for px, py in label_positions:
            fig.add_annotation(
                x=px, y=py, showarrow=False, align="center",
                text=f"<b>{info['line1']}</b><br><span style='font-size:10px'>{info['line2']}</span>",
                font=dict(size=12, color=INK),
            )
        fig.add_trace(go.Scatter(
            x=[lx], y=[ly], mode="markers", marker=dict(size=28, opacity=0),
            hovertemplate=f"{zone_name}<br>{info['line1']} · {info['line2']}<extra></extra>",
        ))
    # extra horizontal padding so the corner-3 labels (centered on the narrow
    # corner strips) have room to render without clipping at the plot edge
    fig.update_xaxes(range=[-_HALF_W - 6.5, _HALF_W + 6.5], visible=False)
    fig.update_yaxes(range=[_BASELINE - 1, _TOP + 1], visible=False,
                     scaleanchor="x", scaleratio=1)
    fig = _base_layout(fig, 375, title)
    # st.plotly_chart defaults to width="stretch", which forces this chart's
    # iframe to the parent container's width on every render. That fights
    # scaleanchor/scaleratio=1 above (the court's width is derived FROM the
    # fixed height to keep a true 1:1 aspect ratio, not from the container),
    # and the two didn't reliably agree on a final size -- producing the
    # inconsistent big/small rendering between two side-by-side instances.
    # An explicit width matching that derived aspect ratio, paired with the
    # caller passing width="content" to st.plotly_chart, makes the chart's
    # own natural size authoritative instead.
    fig.update_layout(width=600)
    return fig


