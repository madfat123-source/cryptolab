"""Confirmed pivot zones and explainable quality scores."""
from __future__ import annotations

from datetime import timedelta

import numpy as np
import pandas as pd

INTERVAL_SECONDS = {"15m": 900, "1h": 3600, "4h": 14400, "1d": 86400}
SCALE_IMPORTANCE = {"Micro": 1, "Swing": 2, "Macro": 3}
QUALITY_WEIGHTS = {
    "Touch score": 0.25, "Reaction strength": 0.30, "Recency score": 0.15,
    "Structural importance": 0.15, "Zone integrity": 0.15,
}


def candle_duration(timeframe: str) -> timedelta:
    """Return the duration used to convert Binance open timestamps to UTC closes."""
    return timedelta(seconds=INTERVAL_SECONDS[timeframe])


def confirmed_extremes(analysis: dict, timeframe: str) -> pd.DataFrame:
    """Return pivot evidence including the close time of the confirming candle."""
    duration = candle_duration(timeframe)
    window = analysis["window"]
    frames = []
    for scale, result in analysis["scales"].items():
        pivots = result["pivots"].copy()
        if pivots.empty:
            continue
        pivots["confirmed_at"] = window["time"].iloc[pivots["index"] + result["right"]].array + duration
        pivots["scale"] = scale
        pivots["importance"] = SCALE_IMPORTANCE[scale]
        pivots["timeframe"] = timeframe
        frames.append(pivots)
    if not frames:
        return pd.DataFrame(columns=["index", "time", "price", "kind", "confirmed_at",
                                     "scale", "importance", "timeframe"])
    return pd.concat(frames, ignore_index=True)


def _touches(window: pd.DataFrame, lower: float, upper: float, available: int) -> list[tuple[int, int]]:
    intersects = (window["high"].to_numpy() >= lower) & (window["low"].to_numpy() <= upper)
    previous_close = window["close"].to_numpy()
    touches = []
    last_overlap = available
    for i in range(available + 1, len(window)):
        if not intersects[i]:
            continue
        side = 1 if previous_close[i - 1] > upper else -1 if previous_close[i - 1] < lower else 0
        if side and i - last_overlap >= 2:
            touches.append((i, side))
        last_overlap = i
    return touches


def zone_distance(price: float, zone: dict) -> float:
    """Absolute distance to the nearest zone boundary, or zero inside it."""
    return max(zone["Lower bound"] - price, price - zone["Upper bound"], 0.0)


def find_zones(
    analysis: dict, timeframe: str, *, method: str = "ATR", tolerance: float = 0.5,
    reaction_horizon: int = 10, half_life: float = 50, minimum_touches: int = 0,
    weights: dict[str, float] | None = None,
) -> list[dict]:
    """Build zones from a closed-candle analysis snapshot for one timeframe."""
    if method not in {"ATR", "Percentage"} or min(tolerance, reaction_horizon, half_life) <= 0:
        raise ValueError("Select a clustering method and positive parameters.")
    window = analysis["window"]
    atr = analysis["atr"]
    valid_atr = np.isfinite(atr) and atr > 0
    if method == "ATR" and not valid_atr:
        return []
    extremes = confirmed_extremes(analysis, timeframe)
    if extremes.empty:
        return []
    keys = ["index", "kind"]
    unique = (
        extremes.groupby(keys, as_index=False)
        .agg(price=("price", "first"), confirmed_at=("confirmed_at", "min"),
             importance=("importance", "max"))
        .sort_values("price", kind="stable")
    )
    clusters = []
    anchor = None
    for pivot in unique.itertuples(index=False):
        width = atr * tolerance if method == "ATR" else (anchor or pivot.price) * tolerance / 100
        if anchor is None or pivot.price - anchor > width:
            anchor = pivot.price
            clusters.append([])
        clusters[-1].append(pivot)
    close = float(window["close"].iloc[-1])
    duration = candle_duration(timeframe)
    closes_at = window["time"] + duration
    selected_weights = QUALITY_WEIGHTS if weights is None else {
        name: max(0.0, weights.get(name, 0.0)) for name in QUALITY_WEIGHTS
    }
    total_weight = sum(selected_weights.values())
    zones = []
    for pivots in clusters:
        if len(pivots) < 2:
            continue
        lower, upper = pivots[0].price, pivots[-1].price
        center = (lower + upper) / 2
        # Give identical pivot prices a visible band inside the clustering tolerance.
        if lower == upper:
            padding = (atr * tolerance if method == "ATR" else center * tolerance / 100) / 4
            lower, upper = lower - padding, upper + padding
        available_at = max(pivot.confirmed_at for pivot in pivots)
        available = int(closes_at.searchsorted(available_at))
        touches = _touches(window, lower, upper, available)
        if len(touches) < minimum_touches:
            continue
        favorable, adverse, breaks, completed_sides = [], [], [], []
        for i, side in touches:
            if i + reaction_horizon >= len(window):
                continue
            after = window.iloc[i + 1:i + reaction_horizon + 1]
            entry = float(window["close"].iloc[i])
            if side > 0:
                moves = after["high"].max() - entry, entry - after["low"].min()
                broken = bool((after["close"] < lower).any())
            else:
                moves = entry - after["low"].min(), after["high"].max() - entry
                broken = bool((after["close"] > upper).any())
            favorable.append(max(0.0, moves[0]))
            adverse.append(max(0.0, moves[1]))
            breaks.append(broken)
            completed_sides.append(side)
        last = touches[-1][0] if touches else available
        mean_favorable = float(np.mean(favorable)) if favorable else 0.0
        mean_adverse = float(np.mean(adverse)) if adverse else 0.0
        integrity = 100 * (1 - np.mean(breaks)) if breaks else 0.0
        role = "Support" if close > upper else "Resistance" if close < lower else "Price Inside Zone"
        status = role
        low_count = sum(p.kind == "Low" for p in pivots)
        origin = touches[0][1] if touches else int(np.sign(2 * low_count - len(pivots)))
        current_side = 1 if role == "Support" else -1
        observed_reversal = any(
            side == current_side and not violation and gain > loss
            for side, violation, gain, loss in zip(completed_sides, breaks, favorable, adverse)
        )
        if role != "Price Inside Zone" and origin == -current_side and not observed_reversal:
            status = "Broken / Inactive" if len(breaks) >= 2 and all(breaks[-2:]) else "Potential Role Reversal"
            if status == "Broken / Inactive":
                integrity = 0.0
        components = {
            "Touch score": 100 * min(1.0, len(touches) / 5),
            "Reaction strength": 100 * min(1.0, max(0, mean_favorable - mean_adverse) / (2 * atr)) if valid_atr else 0.0,
            "Recency score": 100 * 2 ** (-(len(window) - 1 - last) / half_life) if touches else 0.0,
            "Structural importance": 100 * float(np.mean([p.importance for p in pivots])) / 3,
            "Zone integrity": float(integrity),
        }
        quality = sum(components[k] * value for k, value in selected_weights.items()) / total_weight if total_weight else 0.0
        zone = {
            "Type": role, "Timeframe": timeframe, "Center": center, "Lower bound": lower, "Upper bound": upper,
            "Width": upper - lower, "Width %": (upper - lower) / center * 100,
            "Width ATR": (upper - lower) / atr if valid_atr else None,
            "Quality": quality, "Touches": len(touches), "Extremes": len(pivots),
            "Formed at": min(closes_at.iloc[p.index] for p in pivots), "Available at": available_at,
            "Last touch": closes_at.iloc[last] if touches else None, "Status": status,
            "Average reaction ATR": mean_favorable / atr if valid_atr and favorable else None,
            "Average adverse ATR": mean_adverse / atr if valid_atr and adverse else None,
            "Average reaction %": mean_favorable / center * 100 if favorable else None,
            "Average adverse %": mean_adverse / center * 100 if adverse else None,
            "Completed reactions": len(breaks), "Violations": sum(breaks), **components,
        }
        distance = zone_distance(close, zone)
        zone.update({"Distance %": distance / close * 100, "Distance ATR": distance / atr if valid_atr else None})
        zones.append(zone)
    return sorted(zones, key=lambda zone: -zone["Quality"])


def add_confluence(zones: list[dict], timeframe_weights: dict[str, float]) -> list[dict]:
    """Annotate each zone with directly overlapping zones on other timeframes."""
    annotated = []
    for zone in zones:
        overlaps = [other for other in zones if other["Timeframe"] != zone["Timeframe"]
                    and max(zone["Lower bound"], other["Lower bound"]) <= min(zone["Upper bound"], other["Upper bound"])]
        timeframes = {zone["Timeframe"], *(other["Timeframe"] for other in overlaps)}
        if overlaps:
            bounds = (min(z["Lower bound"] for z in [zone, *overlaps]),
                      max(z["Upper bound"] for z in [zone, *overlaps]))
        else:
            bounds = (zone["Lower bound"], zone["Upper bound"])
        annotated.append({**zone, "Confluence": ", ".join(sorted(timeframes)),
                          "Confluence count": len(timeframes), "Confluence lower": bounds[0],
                          "Confluence upper": bounds[1],
                          "Confluence weight": sum(timeframe_weights.get(tf, 0.0) for tf in timeframes)})
    return annotated
