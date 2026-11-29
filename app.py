from __future__ import annotations
import pandas as pd
import plotly.graph_objects as go
import requests
import streamlit as st

from cryptolab.analysis import DEFAULT_SCALES, analyze_timeframe, combine_timeframes
from cryptolab.backtest import run_trend_backtest
from cryptolab.data import fetch_btc_price, fetch_ohlcv, fetch_historical_ohlcv

st.set_page_config(page_title="CryptoLab", page_icon="📈", layout="wide")
st.title("📈 CryptoLab")
st.caption("Market structure research · Binance public market data · Educational analysis, not financial advice")
TF_WEIGHTS = {"15m": 0.5, "1h": 1.0, "4h": 1.5, "1d": 2.0}
TF_LABELS = {"15m": "15 minutes", "1h": "1 hour", "4h": "4 hours", "1d": "1 day"}


@st.fragment(run_every=1)
def show_btc_price():
    try:
        st.session_state.btc_price = fetch_btc_price()
    except (requests.RequestException, ValueError):
        st.caption("Binance quote unavailable. Any displayed price is the last received.")
    price = st.session_state.get("btc_price")
    st.metric("Bitcoin · BTC/USDT", f"{price:,.2f} USDT" if price is not None else "—")


show_btc_price()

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

tab_live, tab_test = st.tabs(["📊 Live market structure", "🧪 Trend detector backtest"])

with tab_live:
    selected_tfs = st.multiselect("Timeframes", list(TF_WEIGHTS), default=["15m", "1h", "4h", "1d"],
        format_func=lambda x: f"{x} · {TF_LABELS[x]}")
    if not symbol:
        st.warning("Enter a trading pair in the sidebar.")
    elif not selected_tfs:
        st.info("Select at least one timeframe.")
    else:
        settings = (symbol, tuple(selected_tfs), live_lookback, scale_configs, max_extremes)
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
            st.session_state.structure_snapshot = (settings, results, errors)
        snapshot = st.session_state.get("structure_snapshot")
        results, errors = {}, {}
        if snapshot and snapshot[0] == settings:
            _, results, errors = snapshot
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
            fig = go.Figure()
            fig.add_trace(go.Candlestick(x=chart_data["time"], open=chart_data["open"], high=chart_data["high"],
                low=chart_data["low"], close=chart_data["close"], name=symbol))
            marker_sizes = {"Micro": 7, "Swing": 10, "Macro": 13}
            for scale_name, scale_result in chart_result["scales"].items():
                pivots = scale_result["pivots"]
                for kind in ["High", "Low"]:
                    subset = pivots[pivots["kind"] == kind]
                    if not subset.empty:
                        fig.add_trace(go.Scatter(x=subset["time"], y=subset["price"], mode="markers",
                            name=f"{scale_name} {kind}",
                            marker={"symbol": "triangle-down" if kind == "High" else "triangle-up", "size": marker_sizes[scale_name]},
                            hovertemplate=f"{scale_name} {kind}<br>%{{x}}<br>%{{y:.4f}}<extra></extra>"))
            fig.update_layout(title=f"{symbol} · {chart_tf} · {chart_result['direction']} · quality {chart_result['trend_quality']:.0f}/100",
                xaxis_title="Time (UTC)", yaxis_title="Price", height=650, xaxis_rangeslider_visible=False)
            st.plotly_chart(fig, use_container_width=True)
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

st.caption("Binance public market data · Only fully closed candles are analysed · No API keys required")
