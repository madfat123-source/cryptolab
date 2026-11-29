"""Streamlit controls and reports for historical research."""
import json
import subprocess
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

import pandas as pd
import plotly.express as px
import streamlit as st

from cryptolab import __version__
from cryptolab.data import fetch_historical_ohlcv
from cryptolab.research import run_research, summarize_models, summarize_reactions


from cryptolab.ui.parameters import field, help_button, set_value, value
from cryptolab.ui.theme import plot_style

def show_research(symbol, timeframe_weights, scales, max_extremes, zone_options, tokens):
    st.subheader("Мастер эксперимента")
    st.caption("Одна временная сетка для всех моделей. Оставьте Test для итоговой проверки.")
    profile = st.session_state.get("oq_research_model")
    modal_config = profile["configuration"] if profile else None
    if profile:
        st.info(f"Конфигурация редактора · {profile['model']} · версия {profile['version']}")
        with st.expander("Точная конфигурация модели"):
            st.json(modal_config, expanded=False)
        if st.button("Сбросить конфигурацию редактора"):
            st.session_state.pop("oq_research_model", None)
            st.rerun()
    step = st.session_state.get("oq_research_step", 1)
    st.caption(f"Шаг {step} из 3 · " + ("История" if step == 1 else "Методология" if step == 2 else "Проверка и запуск"))
    available = list(timeframe_weights)
    if profile:
        available = [tf for tf in available if tf in modal_config["timeframes"]]
    with st.container(border=True):
        if step == 1:
            field("experiment_name")
            a, b = st.columns(2)
            with a:
                field("research_tf", available)
                field("research_count", [300, 500, 750, 1000, 1500, 3000, 5000])
            with b:
                field("research_multi")
                train = field("development")
                validation = field("validation", maximum=95 - train)
                st.caption(f"Test · {100 - train - validation}%")
        elif step == 2:
            a, b, c = st.columns(3)
            with a:
                if not profile:
                    field("research_trend_window")
                field("research_level_window")
                field("research_horizon")
                field("research_reaction")
            with b:
                field("research_entry", ["Next candle open", "Signal close (illustrative)"])
                field("research_sides", ["Both", "Long only", "Short only"])
                field("research_fee")
            with c:
                field("bounce")
                field("break_buffer")
            with st.expander("Фильтры моделей"):
                for key in ("research_min_trend", "research_min_location", "research_min_context"):
                    field(key)
                if not profile:
                    for key in ("research_min_level", "research_near", "research_room"):
                        field(key)
        else:
            st.write("Проверьте выборку, временной шаг и способ условного входа перед запуском.")
        a, b = st.columns(2)
        with a:
            if step > 1 and st.button("Назад", key="research_previous"):
                st.session_state.oq_research_step = step - 1
                st.rerun()
        with b:
            if step < 3 and st.button("Далее", type="primary"):
                st.session_state.oq_research_step = step + 1
                st.rerun()
    timeframe = value("research_tf")
    if timeframe not in available:
        timeframe = available[0]
    count = value("research_count")
    entry = value("research_entry")
    train = value("development")
    validation = min(value("validation"), 95 - train)
    parameters = {
        "trend_lookback": modal_config["live_window"] if profile else value("research_trend_window"),
        "level_lookback": value("research_level_window"),
        "horizon": value("research_horizon"), "reaction_horizon": value("research_reaction"),
        "fee_bps": value("research_fee"), "next_open": entry == "Next candle open",
        "side_filter": {"Both": 0, "Long only": 1, "Short only": -1}[value("research_sides")],
        "min_trend": value("research_min_trend"),
        "min_level": modal_config["context_quality"] if profile else value("research_min_level"),
        "min_location": value("research_min_location"),
        "min_context": value("research_min_context"),
        "proximity": modal_config["context_near"] if profile else value("research_near"),
        "room": modal_config["context_room"] if profile else value("research_room"),
        "target_atr": value("bounce"), "buffer_atr": value("break_buffer"),
        "train_share": train / 100, "validation_share": validation / 100,
        "scales": scales, "max_extremes": max_extremes, "zone_options": zone_options,
    }
    if profile:
        parameters["context_trend_weight"] = modal_config["context_weight"]
    intervals = tuple(available) if value("research_multi") or profile else (timeframe,)
    experiments = st.session_state.setdefault("oq_experiments", {})
    if step == 3:
        st.caption(f"{symbol or 'Инструмент не выбран'} · Binance Spot · {timeframe} · до {count} свечей на интервал")
        st.caption(f"{entry} · {parameters['horizon']} свечей · {parameters['fee_bps']} б.п. · {' / '.join(intervals)}")
        with st.expander("Параметры расчёта"):
            st.json(parameters, expanded=False)
        ready = bool(symbol and value("experiment_name").strip())
        if not ready:
            st.warning("Укажите инструмент и название эксперимента.")
        if st.button("Запустить сравнение моделей", type="primary", disabled=not ready):
            id = uuid4().hex
            config = {
                "id": id, "name": value("experiment_name").strip(), "status": "Выполняется",
                "model": profile["model"] if profile else "comparison",
                "model_version": profile["version"] if profile else __version__,
                "model_configuration": modal_config,
                "methodology": "Walk-forward on closed candles; chronological periods",
                "app_version": __version__, "run_at_utc": datetime.now(timezone.utc).isoformat(),
                "source": "Binance Spot", "symbol": symbol, "base_timeframe": timeframe,
                "parameters": parameters,
            }
            experiments[id] = config
            status = st.progress(0.0, text="Загружаем закрытые свечи и воспроизводим исторические решения…")
            try:
                history = {tf: fetch_historical_ohlcv(symbol, tf, count) for tf in intervals}
                observations, reactions = run_research(
                    history, timeframe, timeframe_weights, progress=status.progress, **parameters,
                )
                config["ranges"] = {tf: {"open_from": str(frame["time"].iloc[0]),
                                        "open_to": str(frame["time"].iloc[-1]), "candles": len(frame)}
                                    for tf, frame in history.items()}
                try:
                    git = subprocess.run(["git", "rev-parse", "HEAD"], cwd=Path(__file__).resolve().parents[1],
                                         capture_output=True, text=True, timeout=2, check=True)
                    config["git_revision"] = git.stdout.strip()
                except (OSError, subprocess.SubprocessError):
                    pass
                config["status"] = "Готов"
                st.session_state.setdefault("oq_experiment_results", {})[id] = (observations, reactions, config)
                set_value("experiment_result", id)
                reports = st.session_state.setdefault("research_comparisons", {})
                reports[(symbol, timeframe)] = summarize_models(observations) if not observations.empty else pd.DataFrame()
                st.success(f"Эксперимент {id[:8]} завершён.")
            except Exception as exc:
                config["status"] = "Ошибка"
                st.error(f"Проверьте историю и настройки перед повторным запуском. {exc}")
            finally:
                status.empty()
    if experiments:
        with st.expander("Журнал экспериментов"):
            st.dataframe([{"ID": row["id"][:8], "Название": row["name"], "Инструмент": row["symbol"],
                           "Версия": row["model_version"], "Статус": row["status"], "Запуск": row["run_at_utc"]}
                          for row in reversed(list(experiments.values()))], hide_index=True)
    completed = st.session_state.get("oq_experiment_results", {})
    if completed:
        chosen = field("experiment_result", list(reversed(completed)),
                       format_func=lambda id: f"{completed[id][2]['name']} · {id[:8]}")
        _show_report(completed[chosen], tokens)
    else:
        st.info("Завершите мастер, чтобы увидеть результаты здесь.")


def _show_report(snapshot, tokens):
    observations, reactions, config = snapshot
    st.caption(f"{config['name']} ? {config['symbol']} ? {config['base_timeframe']} ? {config['run_at_utc']}")
    if observations.empty:
        st.warning("No comparison windows fit the selected periods.")
        return
    comparison = summarize_models(observations)
    st.subheader("Model comparison")
    help_button("Метрики сравнения", "Model comparison", "Покрытие, точность направления и результат после расходов.")
    help_button("Доверительные интервалы", "Wilson interval", "Описательные 95% интервалы для долей.")
    st.caption("Coverage uses all candidate windows. Accuracy and win rates use directional signals. "
               "Wilson intervals are descriptive. Low sample flags indicate fewer than 30 observations.")
    if comparison["low_sample"].any():
        st.warning("Малая выборка · в строках Low Sample меньше 30 направленных сигналов.")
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
    help_button("Метрики реакций", "Reaction study", "Отскоки, пробои, неоднозначные свечи и отклонения.")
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

    period = field("period", ["Development", "Validation", "Test"])
    block = observations[observations["period"] == period]
    signals = block[block["side"] != 0]
    if not signals.empty:
        with st.expander("Compare on common signals"):
            challenger = field("challenger",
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
        st.plotly_chart(plot_style(px.line(equity, x="exit_time", y="equity", color="model",
                                title="Illustrative equity by model"), tokens, height=320), theme=None, width="stretch")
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
            st.plotly_chart(plot_style(px.imshow(means, text_auto=".0f", aspect="auto", title="Trend x level quality: accuracy (%)",
                                      labels={"color": "Accuracy %"}), tokens), theme=None, width="stretch")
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
