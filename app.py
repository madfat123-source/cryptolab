from __future__ import annotations
import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from cryptolab.analysis import DEFAULT_SCALES, analyze_timeframe, combine_timeframes
from cryptolab.data import fetch_ohlcv

st.set_page_config(page_title="CryptoLab", page_icon="📈", layout="wide")
st.title("📈 CryptoLab")
st.caption("Market structure laboratory · Binance public market data · Educational analysis, not financial advice")
TF_WEIGHTS = {"15m": 0.5, "1h": 1.0, "4h": 1.5, "1d": 2.0}
TF_LABELS = {"15m": "15 minutes", "1h": "1 hour", "4h": "4 hours", "1d": "1 day"}

with st.sidebar:
    st.header("Analysis settings")
    symbol = st.text_input("Trading pair", value="BTCUSDT").strip().upper()
    lookback = st.slider("Candles per timeframe", 50, 500, 150, 25)
    max_extremes = st.slider("Recent highs/lows per scale", 3, 8, 5)
    selected_tfs = st.multiselect("Timeframes for combined trend", list(TF_WEIGHTS),
        default=["15m", "1h", "4h", "1d"], format_func=lambda x: f"{x} · {TF_LABELS[x]}")
    st.divider()
    st.subheader("Pivot sensitivity")
    st.caption("A pivot is confirmed only after the selected number of candles to its right have closed.")
    scale_configs = {}
    for name in ["Micro", "Swing", "Macro"]:
        with st.expander(f"{name} pivots", expanded=(name == "Swing")):
            left = st.number_input(f"{name}: candles left", 1, 30, DEFAULT_SCALES[name]["left"], key=f"{name}_left")
            right = st.number_input(f"{name}: candles right", 1, 30, DEFAULT_SCALES[name]["right"], key=f"{name}_right")
            weight = st.slider(f"{name}: weight", 0.0, 5.0, float(DEFAULT_SCALES[name]["weight"]), 0.5, key=f"{name}_weight")
            scale_configs[name] = {"left": int(left), "right": int(right), "weight": float(weight)}
    refresh = st.button("↻ Refresh market data", use_container_width=True)

if not symbol:
    st.warning("Enter a trading pair, for example BTCUSDT.")
    st.stop()
if not selected_tfs:
    st.warning("Select at least one timeframe.")
    st.stop()
if refresh:
    fetch_ohlcv.clear()

results, errors = {}, {}
with st.spinner("Loading candles and analysing market structure..."):
    for tf in selected_tfs:
        try:
            candles = fetch_ohlcv(symbol, tf, limit=min(lookback + 50, 1000))
            results[tf] = analyze_timeframe(candles, lookback, scale_configs, max_extremes)
        except Exception as exc:
            errors[tf] = str(exc)
for tf, message in errors.items():
    st.error(f"{tf}: {message}")
if not results:
    st.stop()

overall = combine_timeframes(results, TF_WEIGHTS)
a, b, c, d = st.columns(4)
a.metric("Combined market structure", overall["direction"])
b.metric("Structure score", f'{overall["structure_score"]:.0f}/100')
c.metric("Timeframe agreement", f'{overall["agreeing"]}/{overall["selected"]}')
d.metric("Weighted agreement", f'{overall["agreement_pct"]:.0f}%')
st.info("Structure score measures directional consistency in confirmed highs/lows. It is not a probability or a prediction of future price.")

st.subheader("Multi-timeframe breakdown")
rows = []
for tf, result in results.items():
    rows.append({"Timeframe": tf, "Candles analysed": result["candles_analysed"],
        "Trend": result["direction"], "Signed score": result["signed_score"],
        "Structure score": result["structure_score"],
        "Pivot settings": " · ".join(f'{name} {v["left"]}/{v["right"]}' for name, v in result["scales"].items())})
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
        if subset.empty:
            continue
        fig.add_trace(go.Scatter(x=subset["time"], y=subset["price"], mode="markers",
            name=f"{scale_name} {kind}",
            marker={"symbol": "triangle-down" if kind == "High" else "triangle-up", "size": marker_sizes[scale_name]},
            hovertemplate=f"{scale_name} {kind}<br>%{{x}}<br>%{{y:.4f}}<extra></extra>"))
fig.update_layout(title=f"{symbol} · {chart_tf} · {chart_result['direction']} · {chart_result['candles_analysed']} candles",
    xaxis_title="Time (UTC)", yaxis_title="Price", height=650, xaxis_rangeslider_visible=False,
    legend_title="Confirmed pivots")
st.plotly_chart(fig, use_container_width=True)

st.subheader(f"Structure details · {chart_tf}")
details = []
for name, r in chart_result["scales"].items():
    details.append({"Scale": name, "Pivot L/R": f'{r["left"]}/{r["right"]}', "Direction": r["direction"],
        "Structure score": r["structure_score"], "HH/HL evidence": r["up_votes"],
        "LH/LL evidence": r["down_votes"], "Comparisons": r["comparisons"],
        "High pivots": r["high_count"], "Low pivots": r["low_count"], "Weight": r["weight"]})
st.dataframe(pd.DataFrame(details), use_container_width=True, hide_index=True)

with st.expander("How to interpret this version"):
    st.markdown("""
    - Micro / Swing / Macro are independent pivot sensitivities. For example, 5/5 means five candles on each side.
    - A pivot is only available after the right-side candles have completed. The marker is drawn on the pivot candle, but it is not known at that time in live trading.
    - Each scale compares up to the configured number of recent confirmed highs and lows. Rising highs and lows support an uptrend; falling highs and lows support a downtrend.
    - Mixed structure is reported as sideways / transition rather than being forced into an up/down label.
    - Higher timeframes carry more weight by default (15m 0.5, 1h 1.0, 4h 1.5, 1d 2.0). These are initial settings, not empirically optimized parameters.
    - Candle lookback and pivot left/right sensitivity are separate settings.
    """)
st.caption("Data source: Binance public REST API. Candles are cached for 60 seconds. No API keys are required.")
