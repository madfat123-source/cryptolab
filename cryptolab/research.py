"""Causal walk-forward comparisons and first-touch event evaluation."""
from __future__ import annotations

from math import sqrt

import numpy as np
import pandas as pd

from cryptolab.analysis import analyze_timeframe, combine_timeframes
from cryptolab.levels import add_confluence, candle_duration, find_zones
from cryptolab.market_context import assess_market

MODELS = ("Trend Only", "Location Only", "Trend + Location", "Trend + Location + Level Quality",
          "Full Market Context", "Always Long", "Always Short", "Momentum")


def evaluate_reaction(after: pd.DataFrame, side: int, entry: float, barrier: float, target: float) -> dict:
    """Score first barrier reached and excursions over the entire observation window."""
    favorable = after["high"] - entry if side > 0 else entry - after["low"]
    adverse = entry - after["low"] if side > 0 else after["high"] - entry
    bounce = favorable >= target
    breach = after["low"] <= barrier if side > 0 else after["high"] >= barrier
    event, bars = "No Resolution", None
    for i, (hit_target, hit_barrier) in enumerate(zip(bounce, breach), 1):
        if hit_target or hit_barrier:
            event = "Ambiguous" if hit_target and hit_barrier else "Bounce" if hit_target else "Break"
            bars = i
            break
    return {"outcome": event, "bars_to_reaction": bars, "mfe": max(0, float(favorable.max())),
            "mae": max(0, float(adverse.max()))}


def _snapshot(frame: pd.DataFrame, stop: int, timeframe: str, trend_lookback: int, level_lookback: int,
              scales: dict | None, max_extremes: int, zone_options: dict) -> tuple[dict, list[dict]]:
    prefix = frame.iloc[max(0, stop - max(trend_lookback, level_lookback)):stop]
    trend = analyze_timeframe(prefix, trend_lookback, scales, max_extremes)
    levels = trend if trend_lookback == level_lookback else analyze_timeframe(prefix, level_lookback, scales, max_extremes)
    return trend, find_zones(levels, timeframe, **zone_options)


def run_research(
    history: dict[str, pd.DataFrame], timeframe: str, timeframe_weights: dict[str, float], *,
    trend_lookback: int = 150, level_lookback: int = 150, horizon: int = 12, reaction_horizon: int = 10,
    fee_bps: float = 10, next_open: bool = True, side_filter: int = 0,
    min_trend: float = 0, min_level: float = 25, min_location: float = 10, min_context: float = 25,
    proximity: float = 0.75, room: float = 1.5, target_atr: float = 1, buffer_atr: float = 0,
    train_share: float = 0.6, validation_share: float = 0.2,
    context_trend_weight: float = 0.6,
    scales: dict | None = None, max_extremes: int = 5, zone_options: dict | None = None,
    progress=None,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Replay snapshots after candle close. Future prices only score frozen decisions."""
    if min(trend_lookback, level_lookback, horizon, reaction_horizon) < 1:
        raise ValueError("Lookbacks and horizons must be positive.")
    if not (0 < train_share < 1 and 0 < validation_share < 1 - train_share):
        raise ValueError("Training and validation must leave a nonempty test fraction.")
    frame = history[timeframe].reset_index(drop=True)
    times = {tf: data["time"] + candle_duration(tf) for tf, data in history.items()}
    first = max(trend_lookback, level_lookback) - 1
    if len(frame) <= first + max(horizon, reaction_horizon):
        raise ValueError("Insufficient candles for the selected lookbacks and horizons.")
    options = zone_options or {}
    edges = (round(len(frame) * train_share), round(len(frame) * (train_share + validation_share)), len(frame))
    periods = ("Development", "Validation", "Test")
    rows, reactions = [], []
    secondary = {}
    trend, zones = _snapshot(frame, first + 1, timeframe, trend_lookback, level_lookback, scales, max_extremes, options)
    closes = times[timeframe].reset_index(drop=True)
    for i in range(first, len(frame) - 1):
        period_idx = int(np.searchsorted(edges, i, side="right"))
        previous = frame.iloc[i]
        price, atr = float(previous["close"]), trend["atr"]
        if i + 1 + reaction_horizon < edges[period_idx] and atr > 0:
            touch = frame.iloc[i + 1]
            candidates = []
            for zone in zones:
                if zone["Quality"] < min_level or zone["Status"] not in {"Support", "Resistance"}:
                    continue
                low, high = zone["Lower bound"], zone["Upper bound"]
                if not (touch.high >= low and touch.low <= high):
                    continue
                side = 1 if price > high and previous.low > high else -1 if price < low and previous.high < low else 0
                if side and (side_filter == 0 or side == side_filter):
                    candidates.append((zone, side))
            if candidates:
                zone, side = max(candidates, key=lambda pair: pair[0]["Quality"])
                entry = float(touch.close)
                barrier = zone["Lower bound"] - buffer_atr * atr if side > 0 else zone["Upper bound"] + buffer_atr * atr
                after = frame.iloc[i + 2:i + 2 + reaction_horizon]
                outcome = evaluate_reaction(after, side, entry, barrier, target_atr * atr)
                if side * (entry - barrier) <= 0:
                    outcome.update(outcome="Break", bars_to_reaction=0)
                opposite = [z for z in zones if z["Status"] == ("Resistance" if side > 0 else "Support")]
                distance = min((abs((z["Lower bound"] if side > 0 else z["Upper bound"]) - price) / atr
                                for z in opposite), default=None)
                reactions.append({"time": closes.iloc[i + 1], "outcome_window_end": closes.iloc[i + 1 + reaction_horizon],
                    "period": periods[period_idx],
                    "zone_type": zone["Type"], "zone_quality": zone["Quality"], "zone_width": zone["Width"],
                    "touches": zone["Touches"], "atr": atr, "approach": "Above" if side > 0 else "Below",
                    "trend": trend["direction"], "trend_quality": trend["trend_quality"], "room_atr": distance,
                    **outcome, "mfe_atr": outcome["mfe"] / atr, "mae_atr": outcome["mae"] / atr,
                    "mfe_pct": outcome["mfe"] / entry * 100, "mae_pct": outcome["mae"] / entry * 100,
                    "forward_pct": side * (float(after["close"].iloc[-1]) / entry - 1) * 100})
        if (i - first) % horizon == 0 and i + horizon < edges[period_idx]:
            trends = {timeframe: trend}
            other_zones = []
            for tf, data in history.items():
                if tf == timeframe:
                    continue
                stop = int(times[tf].searchsorted(closes.iloc[i], side="right"))
                if stop < max(trend_lookback, level_lookback):
                    continue
                if tf not in secondary or secondary[tf][0] != stop:
                    result = _snapshot(data, stop, tf, trend_lookback, level_lookback, scales, max_extremes, options)
                    secondary[tf] = (stop, *result)
                _, trends[tf], tf_zones = secondary[tf]
                other_zones.extend(tf_zones)
            combined = combine_timeframes(trends, timeframe_weights)
            conflict = {"Uptrend", "Downtrend"} <= {signal["direction"] for signal in trends.values()}
            annotated = add_confluence(zones + other_zones, timeframe_weights)
            local = [z for z in annotated if z["Timeframe"] == timeframe]
            baseline = assess_market(price, atr, trend, local, minimum_quality=0, proximity=proximity, room=room)
            location_context = assess_market(price, atr, trend, local, minimum_quality=min_level, proximity=proximity, room=room)
            full = assess_market(price, atr, combined, local, minimum_quality=min_level,
                                 proximity=proximity, room=room, conflicting=conflict,
                                 trend_weight=context_trend_weight, location_weight=1 - context_trend_weight)
            support_gap, resistance_gap = baseline["support_atr"], baseline["resistance_atr"]
            between = support_gap is not None and resistance_gap is not None and baseline["classification"] != "Inside Key Zone"
            long_location = between and support_gap <= proximity and resistance_gap >= room
            short_location = between and resistance_gap <= proximity and support_gap >= room
            loc_side = int(long_location) - int(short_location)
            trend_side = {"Uptrend": 1, "Downtrend": -1}.get(trend["direction"], 0) if trend["trend_quality"] >= min_trend else 0
            combined_side = {"Uptrend": 1, "Downtrend": -1}.get(combined["direction"], 0)
            quality_side = {"Bullish Pullback Context": 1, "Bearish Pullback Context": -1}.get(location_context["classification"], 0)
            full_side = {"Bullish Pullback Context": 1, "Bearish Pullback Context": -1}.get(full["classification"], 0)
            relevant = full["support"] if full_side > 0 else full["resistance"] if full_side < 0 else None
            qualified = quality_side == trend_side and (location_context["location_quality"] or 0) >= min_location
            full_qualified = (full_side == combined_side and combined["trend_quality"] >= min_trend
                              and (full["location_quality"] or 0) >= min_location
                              and (full["context_score"] or 0) >= min_context
                              and (len(history) == 1 or (relevant and relevant["Confluence count"] >= 2)))
            momentum = int(np.sign(price - float(frame["close"].iloc[max(0, i - horizon)])))
            signals = (trend_side, loc_side, trend_side if trend_side == loc_side else 0,
                       trend_side if qualified else 0, full_side if full_qualified else 0, 1, -1, momentum)
            insufficient = (False, support_gap is None or resistance_gap is None,
                            support_gap is None or resistance_gap is None,
                            location_context["support_atr"] is None or location_context["resistance_atr"] is None,
                            full["support_atr"] is None or full["resistance_atr"] is None
                            or (len(history) > 1 and len(trends) < 2), False, False, False)
            entry = float(frame["open"].iloc[i + 1]) if next_open else price
            future = frame.iloc[i + 1:i + horizon + 1]
            market_return = (float(future["close"].iloc[-1]) / entry - 1) * 100
            up_excursion = max(0, float(future["high"].max()) - entry)
            down_excursion = max(0, entry - float(future["low"].min()))
            for model, side, missing in zip(MODELS, signals, insufficient):
                side = side if not side_filter or side == side_filter else 0
                mfe, mae = (up_excursion, down_excursion) if side > 0 else (down_excursion, up_excursion)
                level = baseline["support"] if side > 0 else baseline["resistance"]
                rows.append({"time": closes.iloc[i], "exit_time": closes.iloc[i + horizon], "period": periods[period_idx],
                    "model": model, "side": side, "insufficient_evidence": missing,
                    "entry": entry, "market_pct": market_return,
                    "gross_pct": side * market_return if side else None,
                    "net_pct": side * market_return - fee_bps / 100 if side else None,
                    "trend_quality": trend["trend_quality"], "level_quality": level["Quality"] if side and level else None,
                    "location_quality": full["location_quality"], "room_atr": full["room_atr"],
                    "confluence_count": relevant["Confluence count"] if relevant else None,
                    "context_timeframes": ", ".join(trends),
                    "mfe_pct": mfe / entry * 100 if side else None,
                    "mae_pct": mae / entry * 100 if side else None})
        if progress and (i - first) % 10 == 0:
            progress((i - first) / (len(frame) - first))
        if i + 2 < len(frame):
            trend, zones = _snapshot(frame, i + 2, timeframe, trend_lookback, level_lookback, scales, max_extremes, options)
    if progress:
        progress(1.0)
    return pd.DataFrame(rows), pd.DataFrame(reactions)


def wilson(successes: int, count: int) -> tuple[float, float] | None:
    """Descriptive 95% Wilson interval in percent."""
    if not count:
        return None
    z = 1.96
    rate = successes / count
    denom = 1 + z**2 / count
    center = (rate + z**2 / (2 * count)) / denom
    width = z * sqrt((rate * (1 - rate) + z**2 / (4 * count)) / count) / denom
    return round(max(0, center - width) * 100, 2), round(min(1, center + width) * 100, 2)


def summarize_models(observations: pd.DataFrame, groups=("period", "model")) -> pd.DataFrame:
    """Compare model coverage and returns over the same candidate grid."""
    summaries = []
    for key, block in observations.groupby(list(groups), observed=True, sort=False):
        row = dict(zip(groups, key if isinstance(key, tuple) else (key,)))
        signals = block[block["side"] != 0]
        net, gross = signals["net_pct"], signals["gross_pct"]
        count = len(signals)
        row.update(observations=len(block), signals=count, coverage=100 * count / len(block),
                   insufficient_evidence=int(block["insufficient_evidence"].sum()), low_sample=count < 30)
        if count:
            equity = np.r_[1.0, np.cumprod(np.maximum(0, 1 + net.to_numpy() / 100))]
            wins, losses = net[net > 0], net[net < 0]
            row.update(accuracy=100 * (gross > 0).mean(), accuracy_ci=wilson(int((gross > 0).sum()), count),
                       win_rate_before_costs=100 * (gross > 0).mean(),
                       win_rate=100 * (net > 0).mean(), average=net.mean(), median=net.median(),
                       avg_winner=wins.mean(), avg_loser=losses.mean(), expectancy=net.mean(),
                       profit_factor=wins.sum() / abs(losses.sum()) if len(losses) else float("inf") if len(wins) else None,
                       total_pct=100 * (equity[-1] - 1), max_drawdown=100 * (equity / np.maximum.accumulate(equity) - 1).min(),
                       mfe=signals["mfe_pct"].mean(), mae=signals["mae_pct"].mean(),
                       long_average=net[signals["side"] > 0].mean(), short_average=net[signals["side"] < 0].mean())
        summaries.append(row)
    return pd.DataFrame(summaries)


def summarize_reactions(reactions: pd.DataFrame, groups=("period",)) -> pd.DataFrame:
    """Report all event outcomes, excluding ambiguous bars from rate denominators."""
    if reactions.empty:
        return pd.DataFrame()
    rows = []
    for key, block in reactions.groupby(list(groups), observed=True, sort=False):
        row = dict(zip(groups, key if isinstance(key, tuple) else (key,)))
        outcomes = block["outcome"].value_counts()
        ambiguous = int(outcomes.get("Ambiguous", 0))
        eligible = len(block) - ambiguous
        bounce = int(outcomes.get("Bounce", 0))
        row.update(events=len(block), ambiguous=ambiguous, eligible=eligible,
                   bounce_rate=100 * bounce / eligible if eligible else None,
                   break_rate=100 * outcomes.get("Break", 0) / eligible if eligible else None,
                   unresolved_rate=100 * outcomes.get("No Resolution", 0) / eligible if eligible else None,
                   bounce_ci=wilson(bounce, eligible), low_sample=eligible < 30,
                   mean_mfe_atr=block["mfe_atr"].mean(), mean_mae_atr=block["mae_atr"].mean(),
                   mean_mfe_pct=block["mfe_pct"].mean(), mean_mae_pct=block["mae_pct"].mean(),
                   mean_bars_to_reaction=block.loc[block["outcome"].isin(["Bounce", "Break"]), "bars_to_reaction"].mean())
        rows.append(row)
    return pd.DataFrame(rows)
