"""Confirmed pivots and multi-scale market structure scoring."""
from __future__ import annotations
import numpy as np
import pandas as pd

DEFAULT_SCALES = {
    "Micro": {"left": 2, "right": 2, "weight": 1.0},
    "Swing": {"left": 5, "right": 5, "weight": 2.0},
    "Macro": {"left": 10, "right": 10, "weight": 3.0},
}

def find_pivots(frame: pd.DataFrame, left: int = 2, right: int = 2) -> pd.DataFrame:
    """Return unique pivots confirmed by right subsequent closed candles."""
    if left < 1 or right < 1:
        raise ValueError("Pivot left/right must be at least 1.")
    data = frame.reset_index(drop=True)
    width = left + right + 1
    if len(data) < width:
        return pd.DataFrame(columns=["index", "time", "price", "kind"])
    found = []
    for column, kind, extreme in (("high", "High", np.max), ("low", "Low", np.min)):
        prices = data[column].to_numpy(dtype=float)
        windows = np.lib.stride_tricks.sliding_window_view(prices, width)
        centers = windows[:, left]
        unique = np.isclose(windows, centers[:, None]).sum(axis=1) == 1
        indices = np.flatnonzero(unique & np.isclose(centers, extreme(windows, axis=1))) + left
        for i in indices:
            found.append({"index": i, "time": data.loc[i, "time"], "price": prices[i], "kind": kind})
    if not found:
        return pd.DataFrame(columns=["index", "time", "price", "kind"])
    return pd.DataFrame(found).sort_values(["index", "kind"]).reset_index(drop=True)

def _atr_series(frame: pd.DataFrame, period: int = 14) -> pd.Series:
    prev = frame["close"].shift(1)
    tr = pd.concat([frame["high"] - frame["low"], (frame["high"] - prev).abs(),
                    (frame["low"] - prev).abs()], axis=1).max(axis=1)
    return tr.rolling(period, min_periods=1).mean()

def _classify_one_scale(pivots: pd.DataFrame, atr_value: float, max_extremes: int = 5) -> dict:
    highs = pivots[pivots["kind"] == "High"].tail(max_extremes)["price"].to_numpy(dtype=float)
    lows = pivots[pivots["kind"] == "Low"].tail(max_extremes)["price"].to_numpy(dtype=float)
    hm, lm = np.diff(highs), np.diff(lows)
    threshold = max(atr_value * 0.10, 1e-12)
    up = int(np.sum(hm > threshold) + np.sum(lm > threshold))
    down = int(np.sum(hm < -threshold) + np.sum(lm < -threshold))
    comparisons = len(hm) + len(lm)
    signed = 100.0 * (up - down) / comparisons if comparisons else 0.0
    direction = "Up" if signed >= 20 else "Down" if signed <= -20 else "Sideways / mixed"
    return {"direction": direction, "signed_score": round(float(signed), 1),
        "structure_score": round(abs(float(signed)), 1), "up_votes": up, "down_votes": down,
        "comparisons": comparisons, "high_count": len(highs), "low_count": len(lows),
        "pivot_count": len(pivots), "highs": highs.tolist(), "lows": lows.tolist()}

def analyze_timeframe(frame: pd.DataFrame, lookback: int = 150, scales: dict | None = None,
                      max_extremes: int = 5) -> dict:
    """Analyse a historical prefix; no pivot can use candles beyond its endpoint."""
    if frame.empty:
        raise ValueError("No candles supplied.")
    scales = scales or DEFAULT_SCALES
    window = frame.tail(lookback).reset_index(drop=True)
    atr = float(_atr_series(window).iloc[-1])
    results, weighted, total_weight = {}, [], 0.0
    for name, cfg in scales.items():
        weight = float(cfg.get("weight", 1.0))
        pivots = find_pivots(window, int(cfg["left"]), int(cfg["right"]))
        result = _classify_one_scale(pivots, atr, max_extremes)
        result.update({"left": int(cfg["left"]), "right": int(cfg["right"]),
                       "weight": weight, "pivots": pivots})
        results[name] = result
        if weight > 0:
            weighted.append(result["signed_score"] * weight)
            total_weight += weight
    combined = sum(weighted) / total_weight if total_weight else 0.0
    direction = "Uptrend" if combined >= 20 else "Downtrend" if combined <= -20 else "Sideways / transition"
    sign = 1 if combined >= 20 else -1 if combined <= -20 else 0
    weighted_scales = [(r, r["weight"]) for r in results.values() if r["weight"] > 0]
    if sign and weighted_scales:
        agree_weight = sum(w for r, w in weighted_scales if r["signed_score"] * sign >= 20)
        all_scale_weight = sum(w for _, w in weighted_scales)
        scale_agreement = 100.0 * agree_weight / all_scale_weight if all_scale_weight else 0.0
    else:
        scale_agreement = 0.0
    pivot_count = sum(r["pivot_count"] for r in results.values())
    sufficiency = min(100.0, pivot_count / 12.0 * 100.0)
    quality = (0.50 * abs(combined) + 0.30 * scale_agreement + 0.20 * sufficiency) if sign else 0.0
    return {"direction": direction, "signed_score": round(float(combined), 1),
        "structure_score": round(abs(float(combined)), 1), "trend_quality": round(float(min(100, quality)), 1),
        "scale_agreement": round(float(scale_agreement), 1), "data_sufficiency": round(float(sufficiency), 1),
        "total_pivots": pivot_count, "candles_analysed": len(window), "atr": atr,
        "scales": results, "window": window}

def combine_timeframes(results: dict[str, dict], timeframe_weights: dict[str, float]) -> dict:
    """Combine timeframe evidence; quality is not a forecast probability."""
    available = [(tf, r, float(timeframe_weights.get(tf, 1.0))) for tf, r in results.items()
                 if tf in timeframe_weights and float(timeframe_weights.get(tf, 1.0)) > 0]
    if not available:
        return {"direction": "Insufficient data", "signed_score": 0.0, "structure_score": 0.0,
                "trend_quality": 0.0, "agreeing": 0, "selected": 0, "agreement_pct": 0.0}
    total = sum(w for _, _, w in available)
    signed = sum(r["signed_score"] * w for _, r, w in available) / total
    direction, sign = ("Uptrend", 1) if signed >= 20 else ("Downtrend", -1) if signed <= -20 else ("Sideways / mixed", 0)
    agreeing, agree_weight = 0, 0.0
    quality_avg = sum(r.get("trend_quality", 0.0) * w for _, r, w in available) / total
    if sign:
        for _, r, w in available:
            if (sign == 1 and r["signed_score"] >= 20) or (sign == -1 and r["signed_score"] <= -20):
                agreeing += 1
                agree_weight += w
    agreement = 100.0 * agree_weight / total
    quality = 0.65 * quality_avg + 0.35 * agreement if sign else 0.0
    return {"direction": direction, "signed_score": round(float(signed), 1),
        "structure_score": round(abs(float(signed)), 1), "trend_quality": round(float(quality), 1),
        "agreeing": agreeing, "selected": len(available), "agreement_pct": round(agreement, 1)}
