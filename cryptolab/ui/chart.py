"""Plotly rendering of the existing market structure, zones and OHLCV."""
from pathlib import Path

import plotly.graph_objects as go
from plotly.subplots import make_subplots
import streamlit as st

from cryptolab.levels import candle_duration
from cryptolab.ui.parameters import field, set_value
from cryptolab.ui.theme import plot_style

LAYERS = ("Тренд", "Micro", "Swing", "Macro", "Зоны", "Объём")
TEMPLATES = {"Аналитика": LAYERS, "Чистый график": (), "Свечи и объём": ("Объём",)}
ZONES = ("Support", "Resistance", "Price Inside Zone", "Potential Role Reversal", "Broken / Inactive")
_BRIDGE = st.components.v2.component(
    "cryptolab_chart_view",
    html='<button class="oq-fullscreen" type="button" aria-label="Полноэкранный график">Развернуть ⤢</button>',
    css=""".oq-fullscreen { background: var(--oq-background); color: var(--oq-text); border: 1px solid var(--oq-border);
           border-radius: 6px; min-height: 36px; padding: 0 12px; font: inherit; cursor: pointer; }
           .oq-fullscreen:focus-visible { outline: 2px solid var(--oq-accent); outline-offset: 2px; }""",
    js=Path(__file__).with_name("chart_view.js").read_text(encoding="utf-8-sig"),
    isolate_styles=False,
)


def chart_figure(result, timeframe, symbol, zones, layers, labels, tokens, *, view=None, height=590):
    frame = result["window"]
    with_volume = "Объём" in layers and "volume" in frame
    fig = make_subplots(rows=2 if with_volume else 1, cols=1, shared_xaxes=True,
                        row_heights=[.80, .20] if with_volume else None, vertical_spacing=.025)
    fig.add_trace(go.Candlestick(x=frame["time"], open=frame["open"], high=frame["high"],
                                 low=frame["low"], close=frame["close"], name=symbol,
                                 increasing_line_color=tokens["positive"], decreasing_line_color=tokens["negative"]),
                  row=1, col=1)
    if with_volume:
        colors = [tokens["positive"] if green else tokens["negative"] for green in frame["close"] >= frame["open"]]
        fig.add_trace(go.Bar(x=frame["time"], y=frame["volume"], marker_color=colors, opacity=.62,
                             name="Объём", showlegend=False), row=2, col=1)
    plot_style(fig, tokens, height=height)
    for name, scale in result["scales"].items():
        for kind in ("High", "Low"):
            points = scale["pivots"]
            points = points[points["kind"] == kind]
            if not points.empty and name in layers:
                fig.add_trace(go.Scatter(
                    x=points["time"], y=points["price"], mode="markers", name=f"{name} {kind}",
                    marker={"symbol": "triangle-down" if kind == "High" else "triangle-up",
                            "size": {"Micro": 5, "Swing": 7, "Macro": 9}[name], "color": tokens["accent"]},
                    hovertemplate=f"{name} {kind}<br>%{{x}}<br>%{{y:,.2f}}<extra></extra>",
                ), row=1, col=1)
            if len(points) > 1 and name == "Swing" and "Тренд" in layers:
                fig.add_trace(go.Scatter(x=points["time"], y=points["price"], mode="lines",
                    line=dict(color=tokens["accent"], width=2), opacity=.65, showlegend=False, name=f"Swing {kind}"),
                    row=1, col=1)
    end = frame["time"].iloc[-1] + candle_duration(timeframe)
    for zone in zones if "Зоны" in layers else ():
        start = max(zone["Available at"], frame["time"].iloc[0])
        if start >= end:
            continue
        color = tokens["muted"] if zone["Status"] == "Broken / Inactive" else tokens["warning"]
        fig.add_shape(type="rect", x0=start, x1=end, y0=zone["Lower bound"], y1=zone["Upper bound"],
                      fillcolor=color, opacity=.16, line_width=0, layer="below", row=1, col=1)
        label = f"{zone['Status']} · {zone['Timeframe']} · {zone['Center']:,.2f} · {zone['Quality']:.0f}/100"
        hover = "<br>".join(f"{key}: {zone[key]}" for key in (
            "Lower bound", "Upper bound", "Touches", "Reaction strength", "Recency score", "Structural importance",
            "Zone integrity", "Last touch", "Distance %", "Confluence",
        ))
        fig.add_trace(go.Scatter(x=[start, end], y=[zone["Center"]] * 2,
            mode="lines+text" if labels else "lines", line=dict(color=color, dash="dash"),
            text=["", label] if labels else None, textposition="top left", name=label,
            hovertemplate=f"{label}<br>{hover}<extra></extra>", showlegend=False), row=1, col=1)
    fig.update_xaxes(rangeslider_visible=False, showspikes=True)
    fig.update_yaxes(side="right")
    bottom, top = frame["low"].min(), frame["high"].max()
    pad = max((top - bottom) * .08, top * .0001)
    fig.update_yaxes(range=[bottom - pad, top + pad], autorange=False, row=1, col=1)
    fig.update_layout(dragmode="pan", showlegend=False, hovermode="closest", margin=dict(l=8, r=14, t=12, b=24),
                      uirevision=f"{symbol}:{timeframe}")
    if view:
        for axis, span in view.items():
            if axis == "xaxis":
                fig.update_xaxes(range=span, autorange=False)
            elif axis == "yaxis":
                fig.update_yaxes(range=span, autorange=False, row=1, col=1)
    return fig


def show_chart(snapshot, symbol, tokens):
    results = snapshot["results"]
    with st.container(border=True, key="market_chart"):
        a, b, c = st.columns([3, 3, 2], vertical_alignment="bottom")
        with a:
            tf = field("chart_tf", list(results), format_func=lambda item: "1D" if item == "1d" else item)
        chart_id = f"{symbol}:{tf}"
        with b:
            with st.popover("Слои и шаблоны", icon=":material/layers:"):
                template = field("chart_template", list(TEMPLATES))
                if st.button("Применить шаблон", key="use_chart_template"):
                    set_value("chart_layers", list(TEMPLATES[template]))
                    st.rerun()
                layers = field("chart_layers", list(LAYERS))
                labels = field("chart_labels")
                if "Зоны" in layers:
                    zone_tfs = field("chart_zone_tfs", list(results))
                    zone_types = field("chart_zone_types", list(ZONES))
                    minimum = field("min_zone_quality")
                    maximum = field("max_zones")
                    zones = sorted(
                        (zone for zone in snapshot["zones"] if zone["Timeframe"] in zone_tfs
                         and zone["Status"] in zone_types and zone["Quality"] >= minimum),
                        key=lambda zone: -zone["Quality"],
                    )[:maximum]
                else:
                    zones = []
        with c:
            bridge = _BRIDGE(key="oq_chart_bridge", data={"id": chart_id}, on_view_change=lambda: None)
        views = st.session_state.setdefault("oq_chart_views", {})
        selected_view = getattr(bridge, "view", None)
        if selected_view and selected_view["id"] == chart_id:
            views[chart_id] = selected_view["ranges"]
        result = results[tf]
        fig = chart_figure(result, tf, symbol, zones, layers, labels, tokens, view=views.get(chart_id))
        st.plotly_chart(fig, width="stretch", theme=None, key="oq_price_plot",
                        config={"displaylogo": False, "scrollZoom": True, "responsive": True,
                                "modeBarButtonsToAdd": ["drawline", "drawrect", "eraseshape"]},
                        alt=f"Свечи {symbol} {tf}, слои структуры рынка.")
        closed = result["window"]["time"].iloc[-1] + candle_duration(tf)
        st.caption(f"Binance Spot · {tf} · {result['direction']} · качество {result['trend_quality']:.0f}/100 · "
                   f"закрытие {closed:%d.%m %H:%M} UTC")
    return tf
