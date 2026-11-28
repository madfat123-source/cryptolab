"""Walk-forward event study for evaluating the trend detector."""
from __future__ import annotations
import numpy as np
import pandas as pd
from cryptolab.analysis import analyze_timeframe

def run_trend_backtest(candles: pd.DataFrame, lookback: int = 150, horizon: int = 12,
                       scales: dict | None = None, max_extremes: int = 5,
                       fee_bps: float = 10.0, min_quality: float = 0.0) -> tuple[pd.DataFrame, dict]:
    """Signal at candle close, evaluate close-to-close return after horizon candles.

    Samples are spaced by horizon, so outcome windows do not overlap. Sideways
    and below-threshold quality observations are omitted.
    """
    if lookback < 30:
        raise ValueError("Lookback should be at least 30 candles.")
    if horizon < 1:
        raise ValueError("Forward horizon must be at least one candle.")
    if len(candles) < lookback + horizon + 1:
        raise ValueError(f"Need at least {lookback + horizon + 1} candles for this test.")
    data = candles.reset_index(drop=True).copy()
    rows = []
    for i in range(lookback - 1, len(data) - horizon, horizon):
        result = analyze_timeframe(data.iloc[:i + 1], lookback, scales, max_extremes)
        side = 1 if result["direction"] == "Uptrend" else -1 if result["direction"] == "Downtrend" else 0
        if side == 0 or result["trend_quality"] < min_quality:
            continue
        entry, exit_price = float(data.loc[i, "close"]), float(data.loc[i + horizon, "close"])
        market_return = exit_price / entry - 1.0
        strategy_return = side * market_return - fee_bps / 10000.0
        rows.append({"signal_time": data.loc[i, "time"], "exit_time": data.loc[i + horizon, "time"],
            "direction": result["direction"], "quality": result["trend_quality"],
            "structure_score": result["structure_score"], "scale_agreement": result["scale_agreement"],
            "entry": entry, "exit": exit_price, "market_return_pct": market_return * 100.0,
            "strategy_return_pct": strategy_return * 100.0, "correct_direction": bool(side * market_return > 0)})
    trades = pd.DataFrame(rows)
    if trades.empty:
        return trades, {"signals": 0, "win_rate": 0.0, "directional_accuracy": 0.0,
            "average_market_return_pct": 0.0, "average_strategy_return_pct": 0.0,
            "total_return_pct": 0.0, "max_drawdown_pct": 0.0, "profit_factor": 0.0, "fee_bps": fee_bps}
    returns = trades["strategy_return_pct"].to_numpy(dtype=float) / 100.0
    equity = np.cumprod(1.0 + returns)
    peaks = np.maximum.accumulate(np.r_[1.0, equity])
    drawdowns = np.r_[1.0, equity] / peaks - 1.0
    gains, losses = returns[returns > 0].sum(), abs(returns[returns < 0].sum())
    metrics = {"signals": int(len(trades)), "win_rate": round(float(np.mean(returns > 0) * 100), 2),
        "directional_accuracy": round(float(trades["correct_direction"].mean() * 100), 2),
        "average_market_return_pct": round(float(trades["market_return_pct"].mean()), 4),
        "average_strategy_return_pct": round(float(trades["strategy_return_pct"].mean()), 4),
        "total_return_pct": round(float((equity[-1] - 1) * 100), 2),
        "max_drawdown_pct": round(float(drawdowns.min() * 100), 2),
        "profit_factor": round(float(gains / losses), 3) if losses > 0 else (float("inf") if gains > 0 else 0.0),
        "fee_bps": float(fee_bps)}
    trades["equity"] = equity
    return trades, metrics
