"""Streamlit controls and reports for historical research."""
import json
import subprocess
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
import plotly.express as px
import streamlit as st

from cryptolab import __version__
from cryptolab.data import fetch_historical_ohlcv
from cryptolab.research import run_research, summarize_models, summarize_reactions


def show_research(symbol, timeframe_weights, scales, max_extremes, zone_options):
    st.subheader("Research Lab")
    st.caption("Compare models on a common time grid. Keep Test untouched while choosing settings.")
    a, b, c = st.columns(3)
    with a:
        timeframe = st.selectbox("Research timeframe", tuple(timeframe_weights), index=1)
        count = st.select_slider("Candles per timeframe", [300, 500, 750, 1000, 1500, 3000, 5000], value=500)
        multi = st.checkbox("Multi-timeframe context")
        trend_lookback = st.number_input("Trend lookback", 30, 500, 150)
        level_lookback = st.number_input("Zone lookback", 30, 500, 150)
    with b:
        horizon = st.number_input("Research forward horizon", 1, 96, 12)
        reaction_window = st.number_input("Event forward horizon", 1, 96, 10)
        entry = st.selectbox("Hypothetical entry", ["Next candle open", "Signal close (illustrative)"])
        sides = st.selectbox("Directions", ["Both", "Long only", "Short only"])
        costs = st.number_input("Research round-trip costs (bps)", 0.0, 100.0, 10.0)
    with c:
        train = st.slider("Development share (%)", 30, 80, 60)
        validation = st.slider("Validation share (%)", 5, 95 - train, 20 if train <= 75 else 15)
        st.caption(f"Test share {100 - train - validation}%")
        target = st.number_input("Bounce target (ATR)", 0.1, 10.0, 1.0)
        buffer_atr = st.number_input("Break buffer (ATR)", 0.0, 5.0, 0.0)
    with st.expander("Model filters"):
        min_trend = st.slider("Research minimum trend quality", 0, 100, 0)
        min_level = st.slider("Research minimum level quality", 0, 100, 25)
        min_location = st.slider("Research minimum location quality", 0, 100, 10)
        min_context = st.slider("Research minimum context score", 0, 100, 25)
        proximity = st.number_input("Maximum relevant zone distance (ATR)", 0.1, 5.0, 0.75)
        room = st.number_input("Minimum room to opposite zone (ATR)", 0.1, 10.0, 1.5)
    parameters = {
        "trend_lookback": trend_lookback, "level_lookback": level_lookback, "horizon": horizon,
        "reaction_horizon": reaction_window, "fee_bps": costs, "next_open": entry == "Next candle open",
        "side_filter": {"Both": 0, "Long only": 1, "Short only": -1}[sides],
        "min_trend": min_trend, "min_level": min_level, "min_location": min_location,
        "min_context": min_context, "proximity": proximity, "room": room,
        "target_atr": target, "buffer_atr": buffer_atr, "train_share": train / 100,
        "validation_share": validation / 100, "scales": scales, "max_extremes": max_extremes,
        "zone_options": zone_options,
    }
    if st.button("Run research comparison", type="primary"):
        status = st.progress(0.0, text="Loading closed candles and replaying historical observations")
        try:
            intervals = tuple(timeframe_weights) if multi else (timeframe,)
            history = {tf: fetch_historical_ohlcv(symbol, tf, count) for tf in intervals}
            observations, reactions = run_research(
                history, timeframe, timeframe_weights, progress=status.progress, **parameters,
            )
            config = {
                "app_version": __version__, "run_at_utc": datetime.now(timezone.utc).isoformat(),
                "source": "Binance Spot", "symbol": symbol, "base_timeframe": timeframe,
                "ranges": {tf: {"open_from": str(data["time"].iloc[0]), "open_to": str(data["time"].iloc[-1]),
                                "candles": len(data)} for tf, data in history.items()},
                "parameters": parameters,
            }
            try:
                git = subprocess.run(
                    ["git", "rev-parse", "HEAD"], cwd=Path(__file__).resolve().parents[1],
                    capture_output=True, text=True, timeout=2, check=True,
                )
                config["git_revision"] = git.stdout.strip()
            except (OSError, subprocess.SubprocessError):
                pass
            st.session_state.research_snapshot = observations, reactions, config
            reports = st.session_state.setdefault("research_comparisons", {})
            reports[(symbol, timeframe)] = summarize_models(observations) if not observations.empty else pd.DataFrame()
        except Exception as exc:
            st.error(f"Research run failed: {exc}")
        finally:
            status.empty()
    snapshot = st.session_state.get("research_snapshot")
    if snapshot is None:
        return
    observations, reactions, config = snapshot
    st.caption(f"Last run ? {config['symbol']} ? {config['base_timeframe']} ? {config['run_at_utc']}")
    if observations.empty:
        st.warning("No comparison windows fit the selected periods.")
        return
    comparison = summarize_models(observations)
    st.subheader("Model comparison")
    st.caption("Coverage uses all candidate windows. Accuracy and win rates use directional signals. "
               "Wilson intervals are descriptive. Low sample flags indicate fewer than 30 observations.")
    st.dataframe(comparison, hide_index=True)
    st.download_button("Download model metrics", comparison.to_csv(index=False), "model_metrics.csv", "text/csv")
    reports = st.session_state.get("research_comparisons", {})
    timeframe_tables = [report.assign(timeframe=tf) for (pair, tf), report in reports.items()
                        if pair == config["symbol"] and not report.empty]
    if len(timeframe_tables) > 1:
        with st.expander("Timeframe comparison"):
            st.caption("Latest run per timeframe. Dates, settings and sample counts can differ between runs.")
            st.dataframe(pd.concat(timeframe_tables, ignore_index=True), hide_index=True)
    st.subheader("Level reactions")
    st.caption("Ambiguous bars are reported separately and excluded from reaction rate denominators. "
               "Reaction windows may overlap, so the events are not compounded into equity.")
    reaction_summary = summarize_reactions(reactions)
    if reactions.empty:
        st.info("No level encounters met the selected criteria.")
    else:
        st.dataframe(reaction_summary, hide_index=True)
        st.download_button("Download reaction metrics", reaction_summary.to_csv(index=False),
                           "reaction_metrics.csv", "text/csv")
        reactions = reactions.assign(quality_band=_quality_band(reactions["zone_quality"]))
        st.dataframe(summarize_reactions(reactions, ("period", "quality_band")), hide_index=True)
        st.download_button("Download level events", reactions.to_csv(index=False), "level_events.csv", "text/csv")

    period = st.selectbox("Explore a research period", ["Development", "Validation", "Test"])
    block = observations[observations["period"] == period]
    signals = block[block["side"] != 0]
    if not signals.empty:
        with st.expander("Compare on common signals"):
            challenger = st.selectbox("Compare with Trend Only",
                [model for model in observations["model"].unique() if model != "Trend Only"])
            comparison_pair = signals[signals["model"].isin(["Trend Only", challenger])]
            common_times = comparison_pair.groupby("time")["model"].nunique()
            common = comparison_pair[comparison_pair["time"].isin(common_times[common_times == 2].index)]
            if common.empty:
                st.caption("These models did not both signal at any time in this period.")
            else:
                st.dataframe(summarize_models(common, ("model",)), hide_index=True)
        equity = signals.copy()
        equity["equity"] = (1 + equity["net_pct"] / 100).clip(lower=0).groupby(equity["model"]).cumprod()
        st.plotly_chart(px.line(equity, x="exit_time", y="equity", color="model",
                                title="Illustrative equity by model"), use_container_width=True)
        trend = signals[signals["model"] == "Trend Only"].copy()
        if not trend.empty:
            trend["trend_band"] = _quality_band(trend["trend_quality"])
            st.subheader("Trend quality analysis")
            st.dataframe(summarize_models(trend, ("trend_band",)), hide_index=True)
        joint = signals[(signals["model"] == "Trend Only") & signals["level_quality"].notna()].copy()
        if not joint.empty:
            joint["trend_band"] = _quality_band(joint["trend_quality"])
            joint["level_band"] = _quality_band(joint["level_quality"])
            joint["correct"] = joint["gross_pct"] > 0
            heat = joint.groupby(["trend_band", "level_band"], observed=False)["correct"].agg(["mean", "size"])
            means = heat["mean"].unstack() * 100
            st.plotly_chart(px.imshow(means, text_auto=".0f", aspect="auto", title="Trend x level quality: accuracy (%)",
                                      labels={"color": "Accuracy %"}), use_container_width=True)
            st.caption("Sample counts for the heatmap")
            st.dataframe(heat["size"].unstack())
        distances = trend[trend["room_atr"].notna()].copy() if not trend.empty else trend
        if not distances.empty:
            distances["room_band"] = pd.cut(distances["room_atr"], [0, 0.75, 1.5, 3, float("inf")], include_lowest=True)
            st.subheader("Distance to the next zone")
            st.dataframe(summarize_models(distances, ("room_band",)), hide_index=True)
    with st.expander("Signal details"):
        st.dataframe(block, hide_index=True)
    st.download_button("Download research observations", observations.to_csv(index=False),
                       "research_observations.csv", "text/csv")
    st.download_button("Download experiment configuration", json.dumps(config, indent=2),
                       "research_config.json", "application/json")


def _quality_band(values):
    return pd.cut(values, [0, 20, 40, 60, 80, 101], right=False,
                  labels=["0-20", "20-40", "40-60", "60-80", "80-100"])
