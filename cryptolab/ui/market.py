"""Market snapshot, overview and scenario presentation."""
from datetime import datetime, timezone
from html import escape

import pandas as pd
import plotly.graph_objects as go
import requests
import streamlit as st

from cryptolab.analysis import analyze_timeframe, combine_timeframes
from cryptolab.data import fetch_btc_quote, fetch_ohlcv
from cryptolab.levels import add_confluence, candle_duration, find_zones
from cryptolab.market_context import assess_market
from cryptolab.ui.models import TF_WEIGHTS, analysis_arguments
from cryptolab.ui.parameters import field, help_button, remember
from cryptolab.ui.storage import save_record
from cryptolab.ui.theme import plot_style
from cryptolab.plan import calculate_plan


def market_snapshot(symbol, config):
    """Refresh only on explicit user action. Reuse the snapshot on every page."""
    settings = (symbol, config)
    snapshot = st.session_state.get("oq_market")
    matches = snapshot and snapshot["settings"] == settings
    if st.button("Обновить структуру", icon=":material/refresh:"):
        if not symbol or not config["timeframes"]:
            st.warning("Укажите инструмент и выберите хотя бы один таймфрейм в настройках.")
            return None
        results, errors = {}, {}
        scales, max_extremes, zone_options = analysis_arguments(config)
        lookback = config["live_window"]
        with st.spinner("Загрузка закрытых свечей Binance и расчёт структуры…"):
            for tf in config["timeframes"]:
                try:
                    fetch_ohlcv.clear(symbol, tf, lookback + 50)
                    candles = fetch_ohlcv(symbol, tf, lookback + 50)
                    results[tf] = analyze_timeframe(candles, lookback, scales, max_extremes)
                except (requests.RequestException, ValueError) as exc:
                    errors[tf] = str(exc)
            zones = add_confluence(
                [zone for tf, result in results.items() for zone in find_zones(result, tf, **zone_options)], TF_WEIGHTS,
            )
        if results or not matches:
            snapshot = {"settings": settings, "results": results, "errors": errors, "zones": zones,
                        "updated": datetime.now(timezone.utc), "stale": False}
        else:
            snapshot = {**snapshot, "errors": errors, "stale": True}
        st.session_state.oq_market = snapshot
        matches = True
    if not matches:
        st.info("Обновите структуру, чтобы загрузить закрытые свечи для выбранного инструмента и настроек.")
        return None
    if snapshot["errors"]:
        missing = ", ".join(snapshot["errors"])
        if snapshot["stale"]:
            st.warning(f"Свежие свечи недоступны для {missing}. Показан снимок от {snapshot['updated']:%H:%M:%S} UTC.")
        elif snapshot["results"]:
            st.warning(f"Частичные данные. Таймфреймы {missing} недоступны.")
        else:
            st.error("Binance не вернул свечи. Проверьте инструмент и повторите загрузку.")
        with st.expander("Ответ источника"):
            for tf, message in snapshot["errors"].items():
                st.text(f"{tf} — {message}")
    return snapshot if snapshot["results"] else None


@st.fragment(run_every=1)
def quote_strip(symbol):
    saved = st.session_state.setdefault("oq_quotes", {})
    error = False
    try:
        saved[symbol] = (*fetch_btc_quote(symbol), datetime.now(timezone.utc))
    except (requests.RequestException, ValueError):
        error = True
    quote = saved.get(symbol)
    display = '<b class="flat">—</b>'
    source = "Bybit Spot"
    if quote:
        price, pct, received = quote
        tone = "up" if pct > 0 else "down" if pct < 0 else "flat"
        currency = " USDT" if symbol.endswith("USDT") else ""
        display = f'<b class="{tone}">{price:,.2f}{currency}</b> <span class="{tone}">{pct:+.2f}% · 24ч</span>'
        source = f"Bybit Spot · {received:%H:%M:%S} UTC"
    st.html(f'<div class="oq-market"><div><small>{escape(symbol)} · SPOT</small>{display}</div>'
            f'<div><small>Котировка</small>{source}</div></div>')
    if error:
        st.warning("Bybit недоступен. " + ("Показана последняя котировка." if quote else "Цена пока отсутствует."))


def show_mini_history(symbol, tokens):
    try:
        data = fetch_ohlcv(symbol, "15m", 50).tail(36)
    except (requests.RequestException, ValueError):
        st.caption("Закрытия Binance · история недоступна.")
        return
    st.caption("Binance · закрытия 15m")
    fig = go.Figure(go.Scatter(x=data["time"], y=data["close"], mode="lines",
                               line={"color": tokens["accent"], "width": 1.6}))
    plot_style(fig, tokens, height=53)
    fig.update_layout(margin={"l": 1, "r": 1, "t": 2, "b": 2})
    fig.update_xaxes(visible=False)
    fig.update_yaxes(visible=False)
    st.plotly_chart(fig, theme=None, key="quote_sparkline", config={"staticPlot": True},
                    alt="Мини-график закрытий Binance за 15-минутные интервалы.")


def show_scenario(snapshot, config, versions, tf=None):
    if not snapshot:
        st.info("Загрузите свечи кнопкой «Обновить структуру» для оценки сценария.")
        return
    results = snapshot["results"]
    tf = tf if tf in results else ("1h" if "1h" in results else next(iter(results)))
    result = results[tf]
    overall = combine_timeframes(results, TF_WEIGHTS)
    local_zones = [zone for zone in snapshot["zones"] if zone["Timeframe"] == tf]
    directions = {r["direction"] for r in results.values()}
    close = float(result["window"]["close"].iloc[-1])
    decided = result["window"]["time"].iloc[-1] + candle_duration(tf)
    context = assess_market(
        close, result["atr"], overall, local_zones,
        minimum_quality=config["context_quality"], proximity=config["context_near"], room=config["context_room"],
        trend_weight=config["context_weight"], location_weight=1 - config["context_weight"],
        conflicting={"Uptrend", "Downtrend"} <= directions,
    )
    st.subheader(context["classification"])
    st.caption(f"{tf} · закрытие {decided:%d.%m %H:%M UTC} · окно {result['candles_analysed']} свечей")
    st.write(f"Направление **{context['direction']}** · качество тренда **{overall['trend_quality']:.0f}/100**")
    st.caption(" · ".join(f"{model} {versions.get(key, 'встроенная')}" for key, model in
                         (("trend", "Структура"), ("levels", "Зоны"), ("context", "Контекст"))))
    columns = st.columns([4, 1])
    with columns[0]:
        st.caption(f"Согласие интервалов {overall['agreeing']}/{overall['selected']} · сила структуры {overall['structure_score']:.0f}/100")
    with columns[1]:
        help_button("Качество тренда", "Trend structure", "Сила структуры и согласованность подтверждённых экстремумов.")
    if context["context_score"] is not None:
        st.caption(f"Location Quality {context['location_quality']:.0f}/100 · Market Context Score {context['context_score']:.0f}/100")
    if context["room_atr"] is not None:
        st.caption(f"До встречной зоны {context['room_atr']:.2f} ATR")
    for name, label in (("support", "Поддержка"), ("resistance", "Сопротивление")):
        zone = context[name]
        if zone:
            st.write(f"{label} · **{zone['Lower bound']:,.2f} – {zone['Upper bound']:,.2f}** · "
                     f"качество {zone['Quality']:.0f}/100 · расстояние {context[f'{name}_pct']:.2f}% · {zone['Confluence']}")
        else:
            st.caption(f"Недостаточно данных · {label.lower()} не выявлена.")
    if context["classification"] in {"Conflicting Structure", "Bullish Near Resistance", "Bearish Near Support"}:
        st.warning("Направление ограничено встречной зоной или конфликтом таймфреймов.")
    support, resistance = context["support"], context["resistance"]
    if support and resistance:
        if context["direction"] == "Uptrend":
            st.caption(f"Подтверждение · удержание выше {support['Upper bound']:,.2f} на закрытии. "
                       f"Отмена · закрытие ниже {support['Lower bound']:,.2f}.")
            st.caption("Альтернативный сценарий · ослабление поддержки после закрытия ниже зоны.")
        elif context["direction"] == "Downtrend":
            st.caption(f"Подтверждение · удержание ниже {resistance['Lower bound']:,.2f} на закрытии. "
                       f"Отмена · закрытие выше {resistance['Upper bound']:,.2f}.")
            st.caption("Альтернативный сценарий · ослабление сопротивления после закрытия выше зоны.")
        else:
            st.caption("Проверка диапазона · наблюдайте реакцию на одну из двух зон. Закрытие вне диапазона отменяет эту гипотезу.")
    st.caption("Условия служат ориентирами последующего наблюдения. Оценки качества — эвристики.")


def show_plan(symbol, risk_default):
    st.subheader("План сделки")
    if "plan_risk" not in st.session_state.get("oq_values", {}):
        remember("plan_risk", risk_default)
    side = field("plan_side", ["Long", "Short"])
    if side == "Short":
        st.caption("Short — гипотетическая оценка на спотовых данных.")
    left, right = st.columns(2)
    with left:
        entry = field("plan_entry")
        target = field("plan_target")
        risk = field("plan_risk")
    with right:
        stop = field("plan_stop")
        capital = field("plan_capital")
        with st.expander("Издержки"):
            fees = field("plan_fee")
    amounts = (entry, stop, target, capital)
    plan = None
    if None in amounts or not symbol:
        st.caption("Укажите инструмент, цены входа, стопа, цели и капитал.")
    else:
        try:
            plan = calculate_plan(side, entry, stop, target, capital, risk, fees)
        except ValueError as exc:
            st.error(str(exc))
    if plan:
        metrics = st.columns(3)
        metrics[0].metric("Количество", f"{plan['quantity']:.6f}", help="Количество единиц базового актива.")
        metrics[1].metric("Чистый R/R", f"{plan['reward_risk']:.2f}", help="Потенциальная чистая прибыль / убыток по стопу.")
        metrics[2].metric("Риск", f"{plan['loss']:,.2f}", help="Убыток при заданной цене стопа с издержками.")
        st.caption(f"Номинал {plan['notional']:,.2f} · потенциальная чистая прибыль {plan['profit']:,.2f}")
    if st.button("Сохранить черновик", type="primary", disabled=plan is None):
        save_record("plans", {"symbol": symbol, "side": side, "entry": entry, "stop": stop, "target": target,
                              "capital": capital, "risk_pct": risk, "fee_bps": fees, **plan})
        st.success("План сохранён в журнале как черновик.")


def show_market_tables(snapshot, tf, symbol):
    results, zones = snapshot["results"], snapshot["zones"]
    with st.expander("Структура таймфреймов"):
        st.dataframe([{"Таймфрейм": interval, "Свечи": r["candles_analysed"], "Тренд": r["direction"],
                       "Качество": r["trend_quality"], "Структура": r["structure_score"],
                       "Согласие масштабов": r["scale_agreement"], "Экстремумы": r["total_pivots"]}
                      for interval, r in results.items()], hide_index=True)
        st.dataframe([{"Масштаб": name, "L/R": f"{r['left']}/{r['right']}", "Направление": r["direction"],
                       "Сила": r["structure_score"], "Up": r["up_votes"], "Down": r["down_votes"],
                       "Сравнения": r["comparisons"], "Пивоты": r["pivot_count"], "Вес": r["weight"]}
                      for name, r in results[tf]["scales"].items()], hide_index=True)
    with st.expander("Поддержка и сопротивление"):
        st.caption("На графике показана текущая геометрия зон от момента подтверждения.")
        help_button("Качество зон", "Price zones", "Касания, завершённые реакции, давность, масштаб и устойчивость.")
        if zones:
            table = pd.DataFrame(zones).sort_values("Quality", ascending=False)
            st.dataframe(table, hide_index=True)
            st.download_button("Скачать зоны CSV", table.to_csv(index=False),
                               file_name=f"{symbol}_levels.csv", mime="text/csv")
        else:
            st.info("Нет зон для выбранных параметров. Увеличьте окно или допустимую ширину кластера.")
