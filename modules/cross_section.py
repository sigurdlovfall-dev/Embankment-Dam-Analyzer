"""
Interactive dam cross-section visualizer using Plotly.
Supports drag-to-edit geometry via Streamlit component callbacks.
Sweco-inspired color palette.
"""

import math
import numpy as np
import plotly.graph_objects as go
from plotly.subplots import make_subplots
from dataclasses import dataclass
from typing import Optional


# ---------------------------------------------------------------------------
# Sweco-inspired color palette
# ---------------------------------------------------------------------------
SWECO = {
    "black":        "#1A1A1A",
    "charcoal":     "#32373C",
    "dark_grey":    "#4A4A4A",
    "mid_grey":     "#6D6E71",
    "light_grey":   "#C8C8C8",
    "off_white":    "#F5F5F5",
    "white":        "#FFFFFF",
    "orange":       "#E85D04",      # Sweco primary orange
    "orange_light": "#FB8500",      # lighter orange accent
    "orange_pale":  "#FFB347",      # very light orange fill
    "teal":         "#0077B6",      # complementary blue-teal
    "teal_light":   "#00B4D8",
    "teal_pale":    "#CAF0F8",
    "green":        "#2D6A4F",
    "sand":         "#D4A373",
    "sand_light":   "#FEFAE0",
    "rock_dark":    "#6B6570",
    "rock_mid":     "#9E9AA7",
    "rock_light":   "#C9C5D0",
    "water":        "#0077B6",
    "water_surface":"#00B4D8",
    "water_fill":   "rgba(0, 119, 182, 0.25)",
    "moraine":      "#A0785A",
    "moraine_light":"#C9A882",
    "filter_color": "#C8C8C8",
    "transition_color": "#9E9AA7",
    "foundation":   "#4A4A4A",
}

# Material fill colors for zones
ZONE_COLORS = {
    "core":         SWECO["moraine"],
    "filter":       SWECO["filter_color"],
    "transition":   SWECO["transition_color"],
    "rockfill":     SWECO["rock_mid"],
    "riprap":       SWECO["rock_dark"],
    "foundation":   SWECO["foundation"],
    "water":        SWECO["water_fill"],
}

ZONE_HATCH = {
    "core":         "/",
    "filter":       ".",
    "transition":   "+",
    "rockfill":     "x",
    "riprap":       "\\",
}


@dataclass
class CrossSectionGeometry:
    """Geometry parameters for dam cross-section drawing."""
    dam_height: float           # H [m]
    crest_width: float          # B [m]
    upstream_slope: float       # n_u (horiz per vert)
    downstream_slope: float     # n_d
    core_width_base: float      # core width at base [m]
    core_width_top: float       # core width at crest [m]
    filter_width: float         # filter zone width [m]
    transition_width: float     # transition zone width [m]
    foundation_depth: float     # depth of foundation shown [m]
    hrv: float                  # water level above base [m]
    dfv: float                  # design flood level above base [m]
    camber: float               # additional height for settlement [m]
    base_elevation: float       # elevation of dam base [m.a.s.l.]


def build_cross_section(geom: CrossSectionGeometry) -> go.Figure:
    """
    Build an interactive Plotly cross-section figure of the embankment dam.
    Returns a Figure with labeled zones, water level, and drag handles.
    """
    H = geom.dam_height
    B = geom.crest_width
    n_u = geom.upstream_slope
    n_d = geom.downstream_slope
    hw = geom.hrv          # water height above base
    elev = geom.base_elevation

    # ---------------------------------------------------------------------------
    # Key x-coordinates (origin at centreline)
    # ---------------------------------------------------------------------------
    half_base_u = n_u * H               # upstream base half-width
    half_base_d = n_d * H               # downstream base half-width
    total_base = half_base_u + B + half_base_d
    x_center = half_base_u + B / 2.0   # centre of dam in drawing coords

    # Dam outline (clockwise from upstream toe)
    x_dam = [0, half_base_u, half_base_u + B, half_base_u + B + half_base_d]
    y_dam = [0, H, H, 0]

    # Core zone (central, trapezoidal)
    cw_base = geom.core_width_base
    cw_top = geom.core_width_top
    core_x_left_base = x_center - cw_base / 2
    core_x_right_base = x_center + cw_base / 2
    core_x_left_top = x_center - cw_top / 2
    core_x_right_top = x_center + cw_top / 2
    core_xs = [core_x_left_base, core_x_left_top, core_x_right_top, core_x_right_base, core_x_left_base]
    core_ys = [0, H, H, 0, 0]

    # Filter zone (upstream side of core)
    fw = geom.filter_width
    filter_u_xs = [
        core_x_left_base - fw,
        core_x_left_top - fw,
        core_x_left_top,
        core_x_left_base,
        core_x_left_base - fw
    ]
    filter_u_ys = [0, H, H, 0, 0]

    # Filter zone (downstream side of core)
    filter_d_xs = [
        core_x_right_base,
        core_x_right_top,
        core_x_right_top + fw,
        core_x_right_base + fw,
        core_x_right_base
    ]
    filter_d_ys = [0, H, H, 0, 0]

    # Transition zone (upstream, between filter and rockfill)
    tw = geom.transition_width
    trans_u_xs = [
        core_x_left_base - fw - tw,
        core_x_left_top - fw - tw,
        core_x_left_top - fw,
        core_x_left_base - fw,
        core_x_left_base - fw - tw
    ]
    trans_u_ys = [0, H, H, 0, 0]

    # Transition zone (downstream)
    trans_d_xs = [
        core_x_right_base + fw,
        core_x_right_top + fw,
        core_x_right_top + fw + tw,
        core_x_right_base + fw + tw,
        core_x_right_base + fw
    ]
    trans_d_ys = [0, H, H, 0, 0]

    # Upstream rockfill (from transition to upstream slope)
    rock_u_xs = [
        0,
        half_base_u,
        core_x_left_top - fw - tw,
        core_x_left_base - fw - tw,
        0
    ]
    rock_u_ys = [0, H, H, 0, 0]

    # Downstream rockfill (from transition to downstream slope)
    rock_d_xs = [
        core_x_right_base + fw + tw,
        core_x_right_top + fw + tw,
        half_base_u + B + half_base_d,
        core_x_right_base + fw + tw
    ]
    rock_d_ys = [0, H, 0, 0]

    # Foundation block
    found_depth = geom.foundation_depth
    found_xs = [-found_depth * 0.3, total_base + found_depth * 0.3,
                total_base + found_depth * 0.3, -found_depth * 0.3, -found_depth * 0.3]
    found_ys = [0, 0, -found_depth, -found_depth, 0]

    # Water polygon (upstream face + water surface)
    water_xs = [0, half_base_u * (hw / H), 0, 0]
    water_ys = [0, hw, hw, 0]

    # ---------------------------------------------------------------------------
    # Figure
    # ---------------------------------------------------------------------------
    fig = go.Figure()

    def filled_zone(xs, ys, color, name, hatch=None, opacity=0.85, line_color=None, line_width=1, showlegend=True):
        lc = line_color or SWECO["charcoal"]
        fig.add_trace(go.Scatter(
            x=xs, y=ys,
            fill="toself",
            fillcolor=color,
            opacity=opacity,
            line=dict(color=lc, width=line_width),
            name=name,
            hoverinfo="name",
            mode="lines",
            showlegend=showlegend,
        ))

    # Draw zones back-to-front
    # Foundation
    filled_zone(found_xs, found_ys, SWECO["foundation"], "Foundation (fjell/løsmasse)",
                line_color=SWECO["dark_grey"], opacity=0.9)

    # Rockfill
    filled_zone(rock_u_xs, rock_u_ys, SWECO["rock_mid"], "Støttefylling (sprengstein)",
                line_color=SWECO["rock_dark"])
    filled_zone(rock_d_xs, rock_d_ys, SWECO["rock_mid"], "Støttefylling (sprengstein)",
                line_color=SWECO["rock_dark"], showlegend=False)

    # Transition zones
    filled_zone(trans_u_xs, trans_u_ys, SWECO["transition_color"], "Overgangssone",
                line_color=SWECO["mid_grey"])
    filled_zone(trans_d_xs, trans_d_ys, SWECO["transition_color"], "Overgangssone",
                line_color=SWECO["mid_grey"], showlegend=False)

    # Filter zones
    filled_zone(filter_u_xs, filter_u_ys, SWECO["filter_color"], "Filtersone",
                line_color=SWECO["mid_grey"])
    filled_zone(filter_d_xs, filter_d_ys, SWECO["filter_color"], "Filtersone",
                line_color=SWECO["mid_grey"], showlegend=False)

    # Core
    filled_zone(core_xs, core_ys, SWECO["moraine"], "Tetningskjerne (morene)",
                line_color=SWECO["black"], line_width=1.5)

    # Water
    filled_zone(water_xs, water_ys, SWECO["water_fill"], "Magasin (HRV)",
                line_color=SWECO["water"], line_width=1.5, opacity=1.0)

    # Dam outline (thick border)
    fig.add_trace(go.Scatter(
        x=x_dam, y=y_dam,
        mode="lines",
        line=dict(color=SWECO["black"], width=2.5),
        name="Dam outline",
        hoverinfo="skip",
        showlegend=False,
    ))

    # ---------------------------------------------------------------------------
    # Water surface line
    # ---------------------------------------------------------------------------
    fig.add_shape(type="line",
        x0=0, y0=hw, x1=half_base_u * (hw / H), y1=hw,
        line=dict(color=SWECO["water"], width=2, dash="dash"),
    )
    fig.add_annotation(
        x=half_base_u * (hw / H) * 0.5, y=hw,
        text=f"<b>HRV {elev + hw:.1f} m.o.h.</b>",
        showarrow=False, font=dict(color=SWECO["water"], size=10),
        xanchor="center", yanchor="bottom",
        bgcolor="rgba(255,255,255,0.75)",
        borderpad=2,
    )

    # DFV line
    dfv_h = geom.dfv
    if dfv_h > 0 and dfv_h != hw:
        fig.add_shape(type="line",
            x0=0, y0=dfv_h, x1=half_base_u * min(dfv_h / H, 1.0), y1=dfv_h,
            line=dict(color=SWECO["orange"], width=1.5, dash="dot"),
        )
        fig.add_annotation(
            x=half_base_u * min(dfv_h / H, 1.0) * 0.5, y=dfv_h,
            text=f"DFV {elev + dfv_h:.1f} m.o.h.",
            showarrow=False, font=dict(color=SWECO["orange"], size=9),
            xanchor="center", yanchor="bottom",
            bgcolor="rgba(255,255,255,0.75)",
            borderpad=2,
        )

    # ---------------------------------------------------------------------------
    # Dimension annotations
    # ---------------------------------------------------------------------------
    # Crest width double-headed arrow (above crest)
    crest_arrow_y = H + H * 0.10
    fig.add_annotation(
        ax=half_base_u, ay=crest_arrow_y,
        x=half_base_u + B, y=crest_arrow_y,
        xref="x", yref="y", axref="x", ayref="y",
        text=f"  B = {B:.1f} m",
        showarrow=True, arrowhead=2, arrowsize=1, arrowwidth=1.5,
        arrowcolor=SWECO["charcoal"],
        font=dict(size=10, color=SWECO["charcoal"]),
        xanchor="left",
    )
    # Second arrow head going the other direction
    fig.add_annotation(
        ax=half_base_u + B, ay=crest_arrow_y,
        x=half_base_u, y=crest_arrow_y,
        xref="x", yref="y", axref="x", ayref="y",
        text="",
        showarrow=True, arrowhead=2, arrowsize=1, arrowwidth=1.5,
        arrowcolor=SWECO["charcoal"],
    )

    # Dam height arrow (right side, outside dam body)
    h_arrow_x = total_base + max(3.0, H * 0.08)
    fig.add_annotation(
        ax=h_arrow_x, ay=0,
        x=h_arrow_x, y=H,
        xref="x", yref="y", axref="x", ayref="y",
        text=f"H={H:.0f} m",
        showarrow=True, arrowhead=2, arrowsize=1, arrowwidth=1.5,
        arrowcolor=SWECO["charcoal"],
        font=dict(size=10, color=SWECO["charcoal"]),
        xanchor="left",
    )
    fig.add_annotation(
        ax=h_arrow_x, ay=H,
        x=h_arrow_x, y=0,
        xref="x", yref="y", axref="x", ayref="y",
        text="",
        showarrow=True, arrowhead=2, arrowsize=1, arrowwidth=1.5,
        arrowcolor=SWECO["charcoal"],
    )

    # Upstream slope label (mid-slope)
    slope_label_x = half_base_u * 0.38
    slope_label_y = H * 0.48
    fig.add_annotation(
        x=slope_label_x, y=slope_label_y,
        text=f"1:{n_u}",
        showarrow=False,
        font=dict(size=10, color=SWECO["white"]),
        bgcolor=SWECO["rock_dark"],
        borderpad=3,
    )

    # Downstream slope label (mid-slope)
    ds_label_x = half_base_u + B + half_base_d * 0.58
    ds_label_y = H * 0.48
    fig.add_annotation(
        x=ds_label_x, y=ds_label_y,
        text=f"1:{n_d}",
        showarrow=False,
        font=dict(size=10, color=SWECO["white"]),
        bgcolor=SWECO["rock_dark"],
        borderpad=3,
    )

    # Core label — inside the core zone itself, vertically centred
    fig.add_annotation(
        x=x_center, y=H * 0.50,
        text=f"<b>Kjerne</b><br>{cw_top:.1f}→{cw_base:.1f} m",
        showarrow=False,
        font=dict(size=9, color=SWECO["white"]),
        bgcolor=SWECO["moraine"],
        bordercolor=SWECO["black"],
        borderwidth=1,
        borderpad=3,
        align="center",
    )

    # ---------------------------------------------------------------------------
    # Drag handle points (interactive control points)
    # ---------------------------------------------------------------------------
    drag_points = {
        "Crest right edge\n(drag to change width)": (half_base_u + B, H),
        "Upstream toe\n(drag to change slope)": (0, 0),
        "Downstream toe\n(drag to change slope)": (total_base, 0),
        "Dam height\n(drag to change H)": (half_base_u + B / 2, H + geom.camber),
    }

    drag_x = [p[0] for p in drag_points.values()]
    drag_y = [p[1] for p in drag_points.values()]
    drag_labels = list(drag_points.keys())

    fig.add_trace(go.Scatter(
        x=drag_x, y=drag_y,
        mode="markers+text",
        marker=dict(
            size=14,
            color=SWECO["orange"],
            symbol="circle",
            line=dict(color=SWECO["white"], width=2),
        ),
        text=[""] * len(drag_x),
        customdata=drag_labels,
        name="Drag handles",
        hovertext=drag_labels,
        hoverinfo="text",
        showlegend=False,
    ))

    # ---------------------------------------------------------------------------
    # Ground surface line
    # ---------------------------------------------------------------------------
    fig.add_shape(type="line",
        x0=-found_depth * 0.3, y0=0,
        x1=total_base + found_depth * 0.3, y1=0,
        line=dict(color=SWECO["black"], width=1.5),
    )

    # Hatching for foundation (using SVG pattern simulation via shapes)
    # Add subtle diagonal lines across foundation
    for i in range(0, int(total_base) + 5, 3):
        x_s = i
        fig.add_shape(type="line",
            x0=x_s, y0=0, x1=x_s - found_depth * 0.5, y1=-found_depth,
            line=dict(color=SWECO["mid_grey"], width=0.5),
            opacity=0.4,
        )

    # ---------------------------------------------------------------------------
    # Layout
    # ---------------------------------------------------------------------------
    margin_x = H * 0.3
    margin_y_top = H * 0.25
    margin_y_bot = found_depth * 1.3

    fig.update_layout(
        height=540,
        title=dict(
            text="<b>Fyllingsdamtverrsnitt</b>",
            font=dict(family="Arial, sans-serif", size=13, color=SWECO["black"]),
            x=0,
            y=0.98,
        ),
        paper_bgcolor=SWECO["off_white"],
        plot_bgcolor=SWECO["white"],
        xaxis=dict(
            title=dict(text="Horisontal avstand [m]", font=dict(size=11)),
            showgrid=True,
            gridcolor=SWECO["light_grey"],
            gridwidth=0.5,
            zeroline=True,
            zerolinecolor=SWECO["charcoal"],
            zerolinewidth=1,
            range=[-margin_x, total_base + margin_x],
            tickfont=dict(family="Arial", size=10),
            nticks=10,
        ),
        yaxis=dict(
            title=dict(text=f"Høyde [m]  (bunn = {elev:.0f} m.o.h.)", font=dict(size=11)),
            showgrid=True,
            gridcolor=SWECO["light_grey"],
            gridwidth=0.5,
            zeroline=True,
            zerolinecolor=SWECO["charcoal"],
            zerolinewidth=1,
            range=[-margin_y_bot, H + margin_y_top],
            tickfont=dict(family="Arial", size=10),
            nticks=8,
        ),
        legend=dict(
            bgcolor="rgba(245,245,245,0.88)",
            bordercolor=SWECO["light_grey"],
            borderwidth=1,
            font=dict(family="Arial", size=9),
            x=0.01, y=0.99,
            xanchor="left", yanchor="top",
            traceorder="normal",
            itemsizing="constant",
            itemwidth=30,
        ),
        margin=dict(l=65, r=20, t=40, b=50),
        hovermode="closest",
        font=dict(family="Arial, sans-serif"),
        dragmode="pan",
    )

    # Y-axis ticks showing m.a.s.l. elevation labels at clean intervals
    step = max(5, int(H // 6 / 5) * 5)   # round to nearest 5 m
    tick_vals = list(range(int(-found_depth), int(H) + int(margin_y_top) + 1, step))
    fig.update_yaxes(
        tickvals=tick_vals,
        ticktext=[f"{v + elev:.0f}" for v in tick_vals],
    )

    return fig


def dam_geometry_from_inputs(geom_input, core_width_hrv: float = 4.0, camber: float = 0.3) -> CrossSectionGeometry:
    """Convert DamGeometry inputs to CrossSectionGeometry."""
    H = geom_input.dam_height
    hrv_above_base = geom_input.hrv - geom_input.dam_base_elevation
    dfv_above_base = geom_input.dfv - geom_input.dam_base_elevation

    # Core proportions: base wider than top
    core_base = max(4.0, core_width_hrv + H / 3.0)
    core_top = max(2.0, core_width_hrv)

    return CrossSectionGeometry(
        dam_height=H,
        crest_width=geom_input.crest_width,
        upstream_slope=geom_input.upstream_slope,
        downstream_slope=geom_input.downstream_slope,
        core_width_base=core_base,
        core_width_top=core_top,
        filter_width=max(1.0, H * 0.04),
        transition_width=max(2.0, H * 0.06),
        foundation_depth=max(3.0, H * 0.1),
        hrv=hrv_above_base,
        dfv=dfv_above_base,
        camber=camber,
        base_elevation=geom_input.dam_base_elevation,
    )
