import unittest
from datetime import timedelta

import pandas as pd

from cryptolab.levels import add_confluence, confirmed_extremes, find_zones
from cryptolab.market_context import assess_market
from cryptolab.research import _snapshot, evaluate_reaction, run_research, summarize_models, summarize_reactions, wilson
from test_backtest import sample_candles


def snapshot():
    window = sample_candles(24)
    window.loc[:, ["high", "low", "close"]] = [105.0, 104.0, 104.5]
    for i in [9, 10, 15, 22]:
        window.loc[i, ["high", "low", "close"]] = [105.0, 100.0, 104.5]
    pivots = pd.DataFrame([(1, 100.0, "Low"), (3, 100.4, "Low"),
                           (5, 100.8, "Low"), (2, 110.0, "High"), (4, 110.1, "High")],
                          columns=["index", "price", "kind"])
    pivots["time"] = window["time"].iloc[pivots["index"]].array
    return {"atr": 1.0, "window": window, "scales": {
        "Micro": {"pivots": pivots, "right": 1},
        "Macro": {"pivots": pivots.iloc[:1], "right": 4},
    }}


class LevelsTests(unittest.TestCase):
    def test_clustering_deduplicates_pivots_and_blocks_chaining(self):
        analysis = snapshot()
        evidence = confirmed_extremes(analysis, "1h")
        self.assertEqual(len(evidence), 6)
        self.assertEqual(evidence.iloc[-1]["confirmed_at"], analysis["window"]["time"].iloc[6])
        zones = find_zones(analysis, "1h", reaction_horizon=5)
        support = next(zone for zone in zones if zone["Type"] == "Support")
        self.assertEqual(support["Extremes"], 2)
        self.assertAlmostEqual(support["Width"], 0.4)
        self.assertEqual(support["Available at"], analysis["window"]["time"].iloc[5])
        self.assertEqual(support["Touches"], 3)
        self.assertEqual(support["Completed reactions"], 2)
        self.assertGreater(support["Quality"], 0)
        self.assertLessEqual(support["Quality"], 100)
        percentage = find_zones(analysis, "1h", method="Percentage", tolerance=1, weights={})
        self.assertEqual(max(z["Extremes"] for z in percentage), 3)
        self.assertTrue(all(z["Quality"] == 0 for z in percentage))
        self.assertEqual(find_zones({**analysis, "atr": 0}, "1h"), [])
        self.assertEqual(find_zones({**analysis, "scales": {}}, "1h"), [])

    def test_confluence_and_market_context(self):
        zones = find_zones(snapshot(), "1h")
        support = next(zone for zone in zones if zone["Type"] == "Support")
        annotated = add_confluence([support, {**support, "Timeframe": "4h"}], {"1h": 1, "4h": 1.5})
        self.assertEqual(annotated[0]["Confluence count"], 2)
        self.assertEqual(annotated[0]["Confluence weight"], 2.5)
        trend = {"direction": "Uptrend", "trend_quality": 60}
        context = assess_market(100.6, 1.0, trend, zones, minimum_quality=0)
        self.assertEqual(context["classification"], "Bullish Pullback Context")
        self.assertAlmostEqual(context["support_atr"], 0.2)
        self.assertEqual(assess_market(100.2, 1.0, trend, zones, minimum_quality=0)["classification"], "Inside Key Zone")


class ResearchTests(unittest.TestCase):
    def test_snapshot_cannot_see_appended_candles(self):
        full = sample_candles(130)
        options = {"method": "Percentage", "tolerance": 1.0}
        trend, levels = _snapshot(full.iloc[:100], 100, "1h", 60, 80, None, 5, options)
        extended, extended_levels = _snapshot(full, 100, "1h", 60, 80, None, 5, options)
        self.assertEqual(levels, extended_levels)
        self.assertEqual(trend["direction"], extended["direction"])
        self.assertEqual(trend["trend_quality"], extended["trend_quality"])

    def test_ambiguous_bar_and_excursions(self):
        outcome = evaluate_reaction(pd.DataFrame({"high": [103, 101], "low": [97, 99]}), 1, 100, 98, 2)
        self.assertEqual(outcome, {"outcome": "Ambiguous", "bars_to_reaction": 1, "mfe": 3.0, "mae": 3.0})
        self.assertEqual(wilson(0, 0), None)
        self.assertLess(wilson(5, 10)[0], 50)

    def test_ambiguous_reactions_are_excluded_from_rate_denominator(self):
        reactions = pd.DataFrame({
            "period": ["Test"] * 3, "outcome": ["Bounce", "Break", "Ambiguous"],
            "mfe_atr": [1.0, 0.1, 1.2], "mae_atr": [0.1, 1.0, 1.2],
            "mfe_pct": [1.0, 0.1, 1.2], "mae_pct": [0.1, 1.0, 1.2],
            "bars_to_reaction": [1, 2, 3],
        })
        summary = summarize_reactions(reactions).iloc[0]
        self.assertEqual((summary["events"], summary["eligible"], summary["ambiguous"]), (3, 2, 1))
        self.assertEqual((summary["bounce_rate"], summary["break_rate"]), (50, 50))

    def test_split_boundaries_and_higher_timeframe_future_invariance(self):
        base = sample_candles(80)
        higher = sample_candles(80)
        higher["time"] = pd.date_range("2023-12-22", periods=80, freq="4h", tz="UTC")
        kwargs = dict(trend_lookback=30, level_lookback=30, horizon=4, reaction_horizon=4)
        weights = {"1h": 1, "4h": 1.5}
        observations, events = run_research({"1h": base, "4h": higher}, "1h", weights, **kwargs)
        self.assertTrue(observations["context_timeframes"].str.contains("4h").any())
        for period, stop in [("Development", 48), ("Validation", 64), ("Test", 80)]:
            self.assertTrue((observations.loc[observations["period"] == period, "exit_time"] <= base["time"].iloc[stop - 1] + timedelta(hours=1)).all())
        future = higher.copy()
        future.loc[future["time"] + timedelta(hours=4) > observations["time"].max(), ["high", "low", "close"]] *= 10
        extended, extended_events = run_research({"1h": base, "4h": future}, "1h", weights, **kwargs)
        pd.testing.assert_frame_equal(observations, extended)
        pd.testing.assert_frame_equal(events, extended_events)
        summary = summarize_models(observations)
        baseline = summary[summary["model"] == "Always Long"]
        self.assertTrue((baseline["coverage"] == 100).all())
