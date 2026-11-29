"""Regression coverage for the UI/engine boundary and local drafts."""
import hashlib
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from cryptolab.analysis import DEFAULT_SCALES, analyze_timeframe
from cryptolab.backtest import run_trend_backtest
from cryptolab.plan import calculate_plan
from cryptolab.research import run_research
from cryptolab.ui.models import CONFIG_FIELDS, analysis_arguments
from cryptolab.ui.parameters import PARAMETERS
from cryptolab.ui import storage
from test_backtest import sample_candles


class ObsidianRegressionTests(unittest.TestCase):
    def test_default_editor_configuration_and_v04_reference(self):
        config = {key: PARAMETERS[key].default for key in CONFIG_FIELDS}
        scales, count, options = analysis_arguments(config)
        self.assertEqual(scales, DEFAULT_SCALES)
        self.assertEqual(count, 5)
        data = sample_candles(180)
        trend = analyze_timeframe(data, 100, scales, count)
        self.assertEqual((trend["direction"], trend["trend_quality"], trend["total_pivots"]),
                         ("Uptrend", 93.3, 8))
        trades, metrics = run_trend_backtest(data, 100, 12, scales, count)
        self.assertEqual((metrics["signals"], metrics["directional_accuracy"], metrics["total_return_pct"]),
                         (5, 60.0, 4.57))
        observations, events = run_research({"1h": data}, "1h", {"1h": 1}, trend_lookback=40,
                                            level_lookback=40, horizon=6, scales=scales,
                                            max_extremes=count, zone_options=options)
        def fingerprint(frame):
            return hashlib.sha256(frame.to_json(orient="split", date_format="iso", double_precision=8).encode()).hexdigest()
        self.assertEqual(fingerprint(trades), "e8c3a2b1d369c64b8adfde3e9764a24a73f7b48f3f6d53f5b1954f283e1e418b")
        self.assertEqual(fingerprint(observations), "5ca80d950721906731fb63d5ea38c19af9f743581a59178f9f85a3ce7930c89d")
        self.assertEqual(fingerprint(events), "af6eb68e98a426dcf819ecb63d6c0c1bb246bca5752296c793b9a745d24a3db5")

    def test_registry_validates_numeric_defaults(self):
        for spec in PARAMETERS.values():
            with self.subTest(parameter=spec.id):
                self.assertTrue(spec.summary and spec.explanation and spec.article)
                if spec.kind in {"int", "float"}:
                    self.assertGreater(spec.step, 0)
                    if spec.default is not None:
                        self.assertGreaterEqual(spec.default, spec.minimum)
                        if spec.maximum is not None:
                            self.assertLessEqual(spec.default, spec.maximum)


class TradePlanTests(unittest.TestCase):
    def test_long_risk_and_reward_include_both_fees(self):
        plan = calculate_plan("Long", 100, 90, 120, 1000, 1, 20)
        self.assertAlmostEqual(plan["quantity"], 10 / 10.19)
        self.assertAlmostEqual(plan["reward_risk"], 19.78 / 10.19)
        self.assertEqual(plan["loss"], 10)

    def test_spot_balance_and_wrong_stop_are_rejected(self):
        for case in [("Long", 100, 99.9, 120, 1000, 20, 20),
                     ("Short", 100, 90, 80, 1000, 1, 20),
                     ("Long", 100, 90, 100.01, 1000, 1, 20),
                     ("Short", 100, 101, 80, 1e308, 100, 0)]:
            with self.subTest(case=case):
                with self.assertRaises(ValueError):
                    calculate_plan(*case)

    def test_short_uses_hypothetical_direction(self):
        self.assertAlmostEqual(calculate_plan("Short", 100, 110, 80, 1000, 1, 0)["reward_risk"], 2)


class LocalStateTests(unittest.TestCase):
    def test_preferences_survive_round_trip_and_versions_are_independent(self):
        with TemporaryDirectory() as directory, patch.object(storage, "STATE_DIR", Path(directory)):
            storage.save_preferences({"theme": "Light", "collapsed": True})
            self.assertEqual(storage.preferences(), {"theme": "Light", "collapsed": True})
            old = storage.save_record("models", {"configuration": {"live_window": 150}})
            new = storage.save_record("models", {"configuration": {"live_window": 160}, "parent_id": old["id"]})
            self.assertNotEqual(old["id"], new["id"])
            versions = {version["id"]: version for version in storage.records("models")}
            self.assertEqual(versions[old["id"]]["configuration"]["live_window"], 150)
            self.assertEqual(versions[new["id"]]["configuration"]["live_window"], 160)
