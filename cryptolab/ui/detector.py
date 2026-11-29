"""Legacy trend detector study and its session-persistent results."""
import plotly.graph_objects as go
import streamlit as st

from cryptolab.backtest import run_trend_backtest
from cryptolab.data import fetch_historical_ohlcv
from cryptolab.ui.models import TF_WEIGHTS
from cryptolab.ui.parameters import field, help_button
from cryptolab.ui.theme import plot_style


def show_detector(symbol, scales, max_extremes, tokens):
    st.subheader("Бэктест детектора тренда")
    st.caption("Walk-forward · сигнал на закрытии · неперекрывающиеся горизонты")
    a, b, c = st.columns(3)
    with a:
        timeframe = field("bt_tf", list(TF_WEIGHTS))
        count = field("bt_count", [500, 1000, 1500, 2000, 3000, 4000, 5000])
    with b:
        lookback = field("bt_window")
        horizon = field("bt_horizon", [1, 3, 6, 12, 24, 48, 96])
    with c:
        fee = field("bt_fee")
        quality = field("bt_min")
    if st.button("Запустить бэктест детектора", type="primary", disabled=not symbol):
        if count < lookback + horizon:
            st.warning("Недостаточно истории. Увеличьте число свечей или уменьшите окно и горизонт.")
        else:
            try:
                with st.spinner("Получаем историю Binance и оцениваем детектор…"):
                    history = fetch_historical_ohlcv(symbol, timeframe, count)
                    trades, metrics = run_trend_backtest(history, lookback, horizon, scales, max_extremes, fee, quality)
                st.session_state.oq_detector = (symbol, timeframe, len(history), history["time"].iloc[0],
                                                history["time"].iloc[-1], trades, metrics)
            except Exception as exc:
                st.error(f"Не удалось завершить бэктест. Проверьте историю и повторите. {exc}")
    saved = st.session_state.get("oq_detector")
    if not saved:
        st.info("Запустите расчёт, чтобы увидеть результаты и выгрузить сигналы.")
        return
    saved_symbol, tf, rows, first, last, trades, metrics = saved
    st.caption(f"Последний прогон · {saved_symbol} {tf} · {rows} свечей · {first} — {last} UTC")
    if not metrics["signals"]:
        st.warning("Нет направленных сигналов. Уменьшите порог качества или увеличьте историю.")
        return
    if metrics["signals"] < 30:
        st.warning("Малая выборка · меньше 30 сигналов.")
    help_button("Метрики детектора", "Walk-forward", "Точность считает направления, а Win Rate вычитает комиссию.")
    fields = (
        ("Сигналы", metrics["signals"], "Неперекрывающиеся направленные наблюдения."),
        ("Точность направления", f"{metrics['directional_accuracy']:.1f}%", "Доля движений в направлении сигнала."),
        ("Win Rate после расходов", f"{metrics['win_rate']:.1f}%", "Доля наблюдений с положительной чистой доходностью."),
        ("Условный результат", f"{metrics['total_return_pct']:.2f}%", "Компаундирование чистых доходностей."),
        ("Средний результат", f"{metrics['average_strategy_return_pct']:.3f}%", "Среднее по направленным сигналам после расходов."),
        ("Макс. просадка", f"{metrics['max_drawdown_pct']:.2f}%", "Максимальное снижение от предыдущего пика."),
        ("Profit Factor", f"{metrics['profit_factor']:.2f}", "Сумма выигрышей, делённая на абсолютную сумму проигрышей."),
        ("Комиссия", f"{metrics['fee_bps']:.1f} б.п.", "Допущение об издержках на вход и выход."),
    )
    for i in (0, 4):
        for column, (name, metric, tip) in zip(st.columns(4), fields[i:i + 4]):
            column.metric(name, metric, help=tip)
    fig = go.Figure(go.Scatter(x=trades["exit_time"], y=trades["equity"], mode="lines"))
    fig.update_layout(xaxis_title="Время выхода, UTC", yaxis_title="Условная кривая, старт = 1")
    st.plotly_chart(plot_style(fig, tokens, height=320), width="stretch", theme=None)
    st.dataframe(trades, hide_index=True)
    st.download_button("Скачать сигналы CSV", trades.to_csv(index=False), f"{saved_symbol}_{tf}_trend_backtest.csv", "text/csv")
