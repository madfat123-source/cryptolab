"""Deterministic assessment of trend and price location."""
from __future__ import annotations

from math import isfinite

from cryptolab.levels import zone_distance


def assess_market(
    price: float, atr: float, trend: dict, zones: list[dict], *,
    minimum_quality: float = 25, proximity: float = 0.75, room: float = 1.5,
    trend_weight: float = 0.6, location_weight: float = 0.4, conflicting: bool = False,
) -> dict:
    """Compare the latest closed price with significant zone boundaries."""
    active = [z for z in zones if z["Quality"] >= minimum_quality
              and z["Status"] not in {"Broken / Inactive", "Potential Role Reversal"}]
    above = sorted((z for z in active if z["Lower bound"] > price), key=lambda z: z["Lower bound"])
    below = sorted((z for z in active if z["Upper bound"] < price), key=lambda z: -z["Upper bound"])
    inside = any(z["Lower bound"] <= price <= z["Upper bound"] for z in active)
    support = below[0] if below else None
    resistance = above[0] if above else None
    valid_atr = isfinite(atr) and atr > 0
    support_gap = zone_distance(price, support) if support else None
    resistance_gap = zone_distance(price, resistance) if resistance else None
    support_atr = support_gap / atr if support_gap is not None and valid_atr else None
    resistance_atr = resistance_gap / atr if resistance_gap is not None and valid_atr else None
    direction = trend["direction"]
    bullish, bearish = direction == "Uptrend", direction == "Downtrend"
    relevant, relevant_atr, opposite_atr = (
        (support, support_atr, resistance_atr) if bullish else (resistance, resistance_atr, support_atr)
    )
    status = "Neutral / Insufficient Evidence"
    location = None
    if conflicting:
        status = "Conflicting Structure"
    elif inside:
        status = "Inside Key Zone"
    elif bullish and resistance_atr is not None and resistance_atr <= proximity:
        status = "Bullish Near Resistance"
    elif bearish and support_atr is not None and support_atr <= proximity:
        status = "Bearish Near Support"
    elif (bullish or bearish) and relevant_atr is not None and opposite_atr is not None:
        closeness = max(0, 1 - relevant_atr / proximity)
        location = relevant["Quality"] * closeness * min(1, opposite_atr / room)
        if relevant_atr <= proximity and opposite_atr >= room:
            status = "Bullish Pullback Context" if bullish else "Bearish Pullback Context"
    elif not (bullish or bearish) and support and resistance:
        status = "Range Context"
    if status in {"Bullish Near Resistance", "Bearish Near Support", "Inside Key Zone"}:
        location = 0.0
    weight = trend_weight + location_weight
    score = ((trend_weight * trend["trend_quality"] + location_weight * location) / weight
             if location is not None and weight > 0 else None)
    return {
        "classification": status, "direction": direction, "location_quality": location, "context_score": score,
        "support": support, "resistance": resistance, "support_atr": support_atr, "resistance_atr": resistance_atr,
        "support_pct": support_gap / price * 100 if support_gap is not None else None,
        "resistance_pct": resistance_gap / price * 100 if resistance_gap is not None else None,
        "room_atr": opposite_atr if (bullish or bearish) and not inside else None,
    }
