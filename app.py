from __future__ import annotations
import pandas as pd
import plotly.graph_objects as go
import requests
import streamlit as st

from cryptolab import __version__
from cryptolab.analysis import DEFAULT_SCALES, analyze_timeframe, combine_timeframes
from cryptolab.backtest import run_trend_backtest
from cryptolab.data import fetch_btc_quote, fetch_ohlcv, fetch_historical_ohlcv
from cryptolab.levels import QUALITY_WEIGHTS, add_confluence, candle_duration, find_zones
from cryptolab.market_context import assess_market
from cryptolab.research_ui import show_research

title = f"CryptoLab v{__version__}"
st.set_page_config(page_title=title, page_icon="📈", layout="wide")
st.title(f"📈 {title}")
st.caption("Market structure research · Binance candles · Educational analysis, not financial advice")
TF_WEIGHTS = {"15m": 0.5, "1h": 1.0, "4h": 1.5, "1d": 2.0}
TF_LABELS = {"15m": "15 minutes", "1h": "1 hour", "4h": "4 hours", "1d": "1 day"}


@st.fragment(run_every=1)
def show_btc_quote():
    try:
        st.session_state.btc_quote = fetch_btc_quote()
    except (requests.RequestException, ValueError):
        st.warning("Bybit quote unavailable. If shown, the quote is the last received.")
    st.caption("Bitcoin · BTC/USDT · Bybit Spot")
    quote = st.session_state.get("btc_quote")
    if quote is None:
        st.markdown("### —")
        return
    price, change_pct = quote
    color = "green" if change_pct > 0 else "red" if change_pct < 0 else "gray"
    st.markdown(f"### :{color}[{price:,.2f} USDT] &nbsp; :{color}[{change_pct:+.2f}%] (24h)")


show_btc_quote()

def get_scale_configs() -> dict:
    configs = {}
    for name in ["Micro", "Swing", "Macro"]:
        with st.expander(f"{name} pivots", expanded=(name == "Swing")):
            left = st.number_input(f"{name}: candles left", 1, 30, DEFAULT_SCALES[name]["left"], key=f"{name}_left")
            right = st.number_input(f"{name}: candles right", 1, 30, DEFAULT_SCALES[name]["right"], key=f"{name}_right")
            weight = st.slider(f"{name}: weight", 0.0, 5.0, float(DEFAULT_SCALES[name]["weight"]), 0.5, key=f"{name}_weight")
            configs[name] = {"left": int(left), "right": int(right), "weight": float(weight)}
    return configs

with st.sidebar:
    st.header("Market settings")
    symbol = st.text_input("Trading pair", value="BTCUSDT").strip().upper()
    st.caption("Trend quality is a heuristic evidence score, not a probability.")
    st.divider()
    st.subheader("Pivot sensitivity")
    scale_configs = get_scale_configs()
    max_extremes = st.slider("Recent highs/lows per scale", 3, 8, 5)
    live_lookback = st.slider("Live analysis candles", 50, 500, 150, 25)
    with st.expander("Support & resistance settings"):
        method = st.selectbox("Clustering method", ["ATR", "Percentage"])
        tolerance = (
            st.slider("Clustering width (ATR)", 0.1, 3.0, 0.5, 0.1)
            if method == "ATR" else st.slider("Clustering width (%)", 0.05, 3.0, 0.5, 0.05)
        )
        zone_options = {
            "method": method, "tolerance": tolerance,
            "reaction_horizon": st.number_input("Reaction horizon (candles)", 1, 100, 10),
            "half_life": st.number_input("Recency half-life (candles)", 1, 500, 50),
            "minimum_touches": st.number_input("Minimum independent touches", 0, 20, 0),
        }
        if st.checkbox("Customize quality weights"):
            zone_options["weights"] = {
                name: st.number_input(f"{name} weight", 0.0, 1.0, weight, 0.05)
                for name, weight in QUALITY_WEIGHTS.items()
            }

tab_live, tab_test, tab_research = st.tabs(["📊 Live market structure", "🧪 Trend detector backtest", "Research Lab"])

with tab_live:
    selected_tfs = st.multiselect("Timeframes", list(TF_WEIGHTS), default=["15m", "1h", "4h", "1d"],
        format_func=lambda x: f"{x} · {TF_LABELS[x]}")
    if not symbol:
        st.warning("Enter a trading pair in the sidebar.")
    elif not selected_tfs:
        st.info("Select at least one timeframe.")
    else:
        settings = (symbol, tuple(selected_tfs), live_lookback, scale_configs, max_extremes, zone_options)
        if st.button("Update market structure"):
            results, errors = {}, {}
            with st.spinner("Loading candles and analysing market structure..."):
                for tf in selected_tfs:
                    try:
                        fetch_ohlcv.clear(symbol, tf, live_lookback + 50)
                        candles = fetch_ohlcv(symbol, tf, live_lookback + 50)
                        results[tf] = analyze_timeframe(candles, live_lookback, scale_configs, max_extremes)
                    except Exception as exc:
                        errors[tf] = str(exc)
            zones = add_confluence(
                [zone for tf, result in results.items() for zone in find_zones(result, tf, **zone_options)],
                TF_WEIGHTS,
            )
            st.session_state.structure_snapshot = (settings, results, errors, zones)
        snapshot = st.session_state.get("structure_snapshot")
        results, errors = {}, {}
        if snapshot and snapshot[0] == settings:
            _, results, errors, zones = snapshot
        else:
            st.info("Click Update market structure to analyse the selected settings.")
        for tf, message in errors.items():
            st.error(f"{tf}: {message}")
        if results:
            overall = combine_timeframes(results, TF_WEIGHTS)
            a, b, c, d = st.columns(4)
            a.metric("Combined structure", overall["direction"])
            b.metric("Trend quality", f'{overall["trend_quality"]:.0f}/100')
            c.metric("Timeframe agreement", f'{overall["agreeing"]}/{overall["selected"]}')
            d.metric("Weighted agreement", f'{overall["agreement_pct"]:.0f}%')
            st.info("Quality combines structural strength, agreement between pivot scales and the amount of pivot evidence. It is not a forecast probability.")
            rows = []
            for tf, result in results.items():
                rows.append({"Timeframe": tf, "Candles": result["candles_analysed"],
                    "Trend": result["direction"], "Quality": result["trend_quality"],
                    "Structure": result["structure_score"], "Scale agreement": result["scale_agreement"],
                    "Pivots found": result["total_pivots"]})
            st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)
            chart_tf = st.selectbox("Chart timeframe", list(results), format_func=lambda x: f"{x} · {TF_LABELS[x]}")
            chart_result = results[chart_tf]
            chart_data = chart_result["window"]
            with st.expander("Market context settings"):
                context_quality = st.slider("Significant zone quality", 0, 100, 25)
                context_near = st.number_input("Near a zone (ATR)", 0.1, 5.0, 0.75)
                context_room = st.number_input("Required room (ATR)", 0.1, 10.0, 1.5)
                trend_weight = st.slider("Trend share of context score", 0.0, 1.0, 0.6)
            decision_time = chart_data["time"].iloc[-1] + candle_duration(chart_tf)
            # Live timeframes can close at different times. Use local zones for location,
            # and expose current cross-timeframe agreement separately.
            local_zones = [zone for zone in zones if zone["Timeframe"] == chart_tf]
            directions = {result["direction"] for result in results.values()}
            context = assess_market(
                float(chart_data["close"].iloc[-1]), chart_result["atr"], overall, local_zones,
                minimum_quality=context_quality, proximity=context_near, room=context_room,
                trend_weight=trend_weight, location_weight=1 - trend_weight,
                conflicting={"Uptrend", "Downtrend"} <= directions,
            )
            with st.expander("Market assessment", expanded=True):
                st.write(f"**{context['classification']}** · {chart_tf} close · bias {context['direction']}")
                st.caption(f"Trend quality {overall['trend_quality']:.0f}/100 · structure "
                           f"{overall['structure_score']:.0f}/100 · agreement {overall['agreeing']}/{overall['selected']}")
                if context["classification"] in {"Conflicting Structure", "Bullish Near Resistance", "Bearish Near Support"}:
                    st.warning("The trend is opposed by another timeframe or a nearby zone.")
                for name in ("support", "resistance"):
                    zone = context[name]
                    if zone:
                        distance = context[f"{name}_atr"]
                        atr_text = f" · {distance:.2f} ATR" if distance is not None else ""
                        st.write(f"{name.title()} {zone['Center']:,.2f} · quality {zone['Quality']:.0f}/100"
                                 f" · {context[f'{name}_pct']:.2f}%{atr_text} · {zone['Confluence']}")
                    else:
                        st.caption(f"No significant {name} within the analysis window.")
                if context["room_atr"] is not None:
                    st.caption(f"Room to the next zone in the trend direction: {context['room_atr']:.2f} ATR.")
                location, score = context["location_quality"], context["context_score"]
                if score is not None:
                    st.caption(f"Location Quality {location:.0f}/100 · Market Context Score {score:.0f}/100")
                else:
                    st.caption("Insufficient evidence for a context score.")
            with st.expander("Chart overlays"):
                show_pivots = st.checkbox("Show pivot markers", value=True)
                show_labels = st.checkbox("Show zone labels", value=True)
                overlay_tfs = st.multiselect("Zone timeframes", list(results), default=list(results))
                overlay_types = st.multiselect("Zone types",
                    ["Support", "Resistance", "Price Inside Zone", "Potential Role Reversal", "Broken / Inactive"],
                    default=["Support", "Resistance", "Price Inside Zone", "Potential Role Reversal"])
                min_zone_quality = st.slider("Minimum level quality", 0, 100, 0)
                max_zones = st.slider("Maximum displayed zones", 1, 30, 8)
            visible_zones = sorted(
                (z for z in zones if z["Timeframe"] in overlay_tfs
                 and z["Status"] in overlay_types and z["Quality"] >= min_zone_quality),
                key=lambda z: -z["Quality"],
            )[:max_zones]
            fig = go.Figure()
            fig.add_trace(go.Candlestick(x=chart_data["time"], open=chart_data["open"], high=chart_data["high"],
                low=chart_data["low"], close=chart_data["close"], name=symbol))
            marker_sizes = {"Micro": 7, "Swing": 10, "Macro": 13}
            chart_scales = chart_result["scales"] if show_pivots else {}
            for scale_name, scale_result in chart_scales.items():
                pivots = scale_result["pivots"]
                for kind in ["High", "Low"]:
                    subset = pivots[pivots["kind"] == kind]
                    if not subset.empty:
                        fig.add_trace(go.Scatter(x=subset["time"], y=subset["price"], mode="markers",
                            name=f"{scale_name} {kind}",
                            marker={"symbol": "triangle-down" if kind == "High" else "triangle-up", "size": marker_sizes[scale_name]},
                            hovertemplate=f"{scale_name} {kind}<br>%{{x}}<br>%{{y:.4f}}<extra></extra>"))
            zone_colors = {"Support": "#3ba272", "Resistance": "#d65a63", "Price Inside Zone": "#c39c42",
                           "Potential Role Reversal": "#a881cc", "Broken / Inactive": "#8b949e"}
            for zone in visible_zones:
                color = zone_colors[zone["Status"]]
                start = max(zone["Available at"], chart_data["time"].iloc[0])
                end = decision_time
                if start >= end:
                    continue
                fig.add_shape(type="rect", x0=start, x1=end, y0=zone["Lower bound"], y1=zone["Upper bound"],
                              fillcolor=color, opacity=0.18, line_width=0, layer="below")
                label = f"{zone['Status']} · {zone['Timeframe']} · {zone['Center']:,.2f} · {zone['Quality']:.0f}/100 · {zone['Touches']} touches"
                hover = "<br>".join(f"{key}: {zone[key]}" for key in (
                    "Lower bound", "Upper bound", "Reaction strength", "Recency score", "Structural importance",
                    "Zone integrity", "Last touch", "Distance %", "Confluence",
                ))
                fig.add_trace(go.Scatter(x=[start, end], y=[zone["Center"]] * 2,
                    mode="lines+text" if show_labels else "lines", line={"color": color, "dash": "dot"},
                    text=["", label] if show_labels else None, textposition="top left", name=label,
                    hovertemplate=f"{label}<br>{hover}<extra></extra>", showlegend=False))
            fig.update_layout(title=f"{symbol} · {chart_tf} · {chart_result['direction']} · quality {chart_result['trend_quality']:.0f}/100",
                xaxis_title="Time (UTC)", yaxis_title="Price", height=650, xaxis_rangeslider_visible=False)
            st.plotly_chart(fig, use_container_width=True)
            st.subheader("Support & resistance levels")
            st.caption("Current zone geometry is projected from the confirmation date. Level Quality is a heuristic.")
            if zones:
                zone_table = pd.DataFrame(zones).sort_values("Quality", ascending=False)
                st.dataframe(zone_table, hide_index=True)
                st.download_button("Download levels CSV", zone_table.to_csv(index=False),
                                   file_name=f"{symbol}_levels.csv", mime="text/csv")
            else:
                st.info("No zones found with the current settings.")
            details = []
            for name, r in chart_result["scales"].items():
                details.append({"Scale": name, "Pivot L/R": f'{r["left"]}/{r["right"]}',
                    "Direction": r["direction"], "Score": r["structure_score"],
                    "Up evidence": r["up_votes"], "Down evidence": r["down_votes"],
                    "Comparisons": r["comparisons"], "Pivots": r["pivot_count"], "Weight": r["weight"]})
            st.subheader(f"Pivot-scale details · {chart_tf}")
            st.dataframe(pd.DataFrame(details), use_container_width=True, hide_index=True)

with tab_test:
    st.subheader("Walk-forward evaluation of the trend detector")
    st.write("At each test point, the detector sees only candles available up to that close. The next N candles are used only to score the result.")
    c1, c2, c3 = st.columns(3)
    with c1:
        test_tf = st.selectbox("Historical timeframe", list(TF_WEIGHTS), index=1, key="bt_tf",
            format_func=lambda x: f"{x} · {TF_LABELS[x]}")
        history_count = st.select_slider("Historical candles to download", options=[500, 1000, 1500, 2000, 3000, 4000, 5000], value=1500)
    with c2:
        bt_lookback = st.slider("Analysis window", 50, 500, 150, 25, key="bt_lookback")
        horizon = st.select_slider("Measure price after", options=[1, 3, 6, 12, 24, 48, 96], value=12,
            format_func=lambda x: f"{x} candles")
    with c3:
        fee_bps = st.number_input("Round-trip costs (basis points)", min_value=0.0, max_value=100.0, value=10.0, step=1.0)
        min_quality = st.slider("Minimum trend quality", 0, 100, 0, 5)
    run_test = st.button("▶ Run historical test", type="primary")
    if run_test:
        if history_count < bt_lookback + horizon:
            st.error("Download more candles or reduce the analysis window / forward horizon.")
        else:
            try:
                with st.spinner(f"Downloading up to {history_count} closed {test_tf} candles and running walk-forward test..."):
                    history = fetch_historical_ohlcv(symbol, test_tf, history_count)
                    trades, metrics = run_trend_backtest(history, bt_lookback, horizon, scale_configs,
                        max_extremes, fee_bps, float(min_quality))
                st.caption(f"Loaded {len(history)} candles · {history['time'].iloc[0]} — {history['time'].iloc[-1]} UTC · test windows do not overlap.")
                if metrics["signals"] == 0:
                    st.warning("No qualifying directional signals. Lower the quality threshold, adjust pivot settings, or increase history.")
                else:
                    m1, m2, m3, m4 = st.columns(4)
                    m1.metric("Signals evaluated", metrics["signals"])
                    m2.metric("Directional accuracy", f'{metrics["directional_accuracy"]:.1f}%')
                    m3.metric("Win rate after costs", f'{metrics["win_rate"]:.1f}%')
                    m4.metric("Total return (illustrative)", f'{metrics["total_return_pct"]:.2f}%')
                    m5, m6, m7, m8 = st.columns(4)
                    m5.metric("Average strategy return", f'{metrics["average_strategy_return_pct"]:.3f}%')
                    m6.metric("Max drawdown", f'{metrics["max_drawdown_pct"]:.2f}%')
                    m7.metric("Profit factor", f'{metrics["profit_factor"]:.2f}')
                    m8.metric("Fee assumption", f'{metrics["fee_bps"]:.1f} bps')
                    equity_fig = go.Figure()
                    equity_fig.add_trace(go.Scatter(x=trades["exit_time"], y=trades["equity"], mode="lines", name="Illustrative equity"))
                    equity_fig.update_layout(title="Compounded non-overlapping signal returns", xaxis_title="Exit time", yaxis_title="Equity (start = 1)", height=350)
                    st.plotly_chart(equity_fig, use_container_width=True)
                    st.subheader("Signal-by-signal results")
                    st.dataframe(trades, use_container_width=True, hide_index=True)
                    st.download_button("Download results as CSV", trades.to_csv(index=False).encode("utf-8"),
                        file_name=f"{symbol}_{test_tf}_trend_backtest.csv", mime="text/csv")
                with st.expander("How to read this backtest"):
                    st.markdown("""
                    - A signal is calculated at candle close. The hypothetical entry is that close; exit is the close after the selected horizon.
                    - Test observations are spaced by the horizon, so forward-return windows do not overlap.
                    - Sideways / transition signals are skipped. The quality filter can skip weak directional signals.
                    - Directional accuracy checks whether the later market return had the same sign as the signal. Win rate also includes configured round-trip costs.
                    - This is a detector event study, not a complete execution simulator. It does not yet model intrabar stops, slippage, funding, order fills or position sizing.
                    - Do not optimize parameters and report performance on the same period. Reserve an untouched out-of-sample period.
                    """)
            except Exception as exc:
                st.error(f"Backtest failed: {exc}")

with tab_research:
    show_research(symbol, TF_WEIGHTS, scale_configs, max_extremes, zone_options)

st.caption("Binance candles · Bybit spot quote · No API keys required")
