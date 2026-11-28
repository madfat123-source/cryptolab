"""Confirmed pivots and multi-scale market structure scoring."""
from __future__ import annotations
import numpy as np
import pandas as pd

DEFAULT_SCALES = {
    "Micro": {"left": 2, "right": 2, "weight": 1.0},
    "Swing": {"left": 5, "right": 5, "weight": 2.0},
    "Macro": {"left": 10, "right": 10, "weight": 3.0},
}

def find_pivots(frame: pd.DataFrame, left: int = 2, right: int = 2, lookback: int = 150) -> pd.DataFrame:
    """Find unique local highs/lows confirmed only after right candles have closed."""
    if left < 1 or right < 1:
        raise ValueError("Pivot left/right must be at least 1.")
    data = frame.tail(max(lookback, left + right + 5)).reset_index(drop=True)
    found = []
    # The last right candles cannot yet confirm a pivot.
    for i in range(left, len(data) - right):
        start, end = i - left, i + right + 1
        hi = data.loc[start:end - 1, "high"].to_numpy(dtype=float)
        lo = data.loc[start:end - 1, "low"].to_numpy(dtype=float)
        current_hi, current_lo = float(data.loc[i, "high"]), float(data.loc[i, "low"])
        if np.isclose(current_hi, np.max(hi)) and np.count_nonzero(np.isclose(hi, current_hi)) == 1:
            found.append({"index": i, "time": data.loc[i, "time"], "price": current_hi, "kind": "High"})
        if np.isclose(current_lo, np.min(lo)) and np.count_nonzero(np.isclose(lo, current_lo)) == 1:
            found.append({"index": i, "time": data.loc[i, "time"], "price": current_lo, "kind": "Low"})
    if not found:
        return pd.DataFrame(columns=["index", "time", "price", "kind"])
    return pd.DataFrame(found).sort_values(["index", "kind"]).reset_index(drop=True)

def _atr(frame: pd.DataFrame, period: int = 14) -> float:
    prev = frame["close"].shift(1)
    tr = pd.concat([frame["high"] - frame["low"], (frame["high"] - prev).abs(),
                    (frame["low"] - prev).abs()], axis=1).max(axis=1)
    value = tr.tail(period).mean()
    return float(value) if pd.notna(value) and value > 0 else float(frame["close"].iloc[-1]) * 0.001

def _classify_one_scale(pivots: pd.DataFrame, atr_value: float, max_extremes: int = 5) -> dict:
    highs = pivots[pivots["kind"] == "High"].tail(max_extremes)["price"].to_numpy(dtype=float)
    lows = pivots[pivots["kind"] == "Low"].tail(max_extremes)["price"].to_numpy(dtype=float)
    high_moves, low_moves = np.diff(highs), np.diff(lows)
    threshold = max(atr_value * 0.10, 1e-12)
    up_votes = int(np.sum(high_moves > threshold) + np.sum(low_moves > threshold))
    down_votes = int(np.sum(high_moves < -threshold) + np.sum(low_moves < -threshold))
    comparisons = len(high_moves) + len(low_moves)
    signed = 100.0 * (up_votes - down_votes) / comparisons if comparisons else 0.0
    direction = "Up" if signed >= 20 else "Down" if signed <= -20 else "Sideways / mixed"
    return {
        "direction": direction, "signed_score": round(float(signed), 1),
        "structure_score": round(abs(float(signed)), 1), "up_votes": up_votes,
        "down_votes": down_votes, "comparisons": comparisons,
        "high_count": len(highs), "low_count": len(lows),
        "highs": highs.tolist(), "lows": lows.tolist(),
    }

def analyze_timeframe(frame: pd.DataFrame, lookback: int = 150, scales: dict | None = None,
                      max_extremes: int = 5) -> dict:
    """Analyse multiple pivot scales over a configurable candle window."""
    scales = scales or DEFAULT_SCALES
    window = frame.tail(lookback).reset_index(drop=True)
    atr_value = _atr(window)
    scale_results, weighted_scores, total_weight = {}, [], 0.0
    for name, config in scales.items():
        pivots = find_pivots(window, int(config["left"]), int(config["right"]), len(window))
        result = _classify_one_scale(pivots, atr_value, max_extremes)
        result.update({"left": int(config["left"]), "right": int(config["right"]),
                       "weight": float(config.get("weight", 1.0)), "pivots": pivots})
        scale_results[name] = result
        weighted_scores.append(result["signed_score"] * result["weight"])
        total_weight += result["weight"]
    combined = sum(weighted_scores) / total_weight if total_weight else 0.0
    direction = "Uptrend" if combined >= 20 else "Downtrend" if combined <= -20 else "Sideways / transition"
    return {"direction": direction, "signed_score": round(float(combined), 1),
            "structure_score": round(abs(float(combined)), 1), "candles_analysed": len(window),
            "atr": atr_value, "scales": scale_results, "window": window}

def combine_timeframes(results: dict[str, dict], timeframe_weights: dict[str, float]) -> dict:
    """Combine timeframe structure scores; this is evidence strength, not probability."""
    available = [(tf, r, float(timeframe_weights.get(tf, 1.0))) for tf, r in results.items()
                 if tf in timeframe_weights and float(timeframe_weights.get(tf, 1.0)) > 0]
    if not available:
        return {"direction": "Insufficient data", "signed_score": 0.0, "structure_score": 0.0,
                "agreeing": 0, "selected": 0, "agreement_pct": 0.0}
    total_weight = sum(w for _, _, w in available)
    signed = sum(r["signed_score"] * w for _, r, w in available) / total_weight
    direction, sign = ("Uptrend", 1) if signed >= 20 else ("Downtrend", -1) if signed <= -20 else ("Sideways / mixed", 0)
    agreeing, agreeing_weight = 0, 0.0
    if sign:
        for _, result, weight in available:
            score = result["signed_score"]
            if (sign == 1 and score >= 20) or (sign == -1 and score <= -20):
                agreeing += 1
                agreeing_weight += weight
    return {"direction": direction, "signed_score": round(float(signed), 1),
            "structure_score": round(abs(float(signed)), 1), "agreeing": agreeing,
            "selected": len(available),
            "agreement_pct": round(100.0 * agreeing_weight / total_weight, 1)}
