import unittest
import numpy as np
import pandas as pd

from cryptolab.analysis import analyze_timeframe, find_pivots
from cryptolab.backtest import run_trend_backtest


def sample_candles(n=420):
    x = np.arange(n, dtype=float)
    close = 100 + 0.035 * x + 3.0 * np.sin(x / 8.0)
    return pd.DataFrame({
        "time": pd.date_range("2024-01-01", periods=n, freq="h", tz="UTC"),
        "open": close - 0.15,
        "high": close + 0.6,
        "low": close - 0.6,
        "close": close,
        "volume": np.full(n, 1000.0),
    })


class AnalysisTests(unittest.TestCase):
    def test_pivot_waits_for_right_confirmation_candle(self):
        frame = pd.DataFrame({
            "time": pd.date_range("2024-01-01", periods=4, freq="h", tz="UTC"),
            "high": [1.0, 3.0, 2.0, 4.0],
            "low": [0.0, 1.0, 0.5, 2.0],
            "open": [0.5, 2.0, 1.0, 3.0],
            "close": [0.5, 2.0, 1.0, 3.0],
            "volume": [1.0, 1.0, 1.0, 1.0],
        })
        pivots = find_pivots(frame, left=1, right=1)
        indices = pivots["index"].tolist()
        self.assertIn(1, indices)
        self.assertNotIn(3, indices)

    def test_analysis_exposes_quality_components(self):
        result = analyze_timeframe(sample_candles(), lookback=150)
        self.assertIn("trend_quality", result)
        self.assertIn("scale_agreement", result)
        self.assertGreaterEqual(result["trend_quality"], 0)
        self.assertLessEqual(result["trend_quality"], 100)

    def test_backtest_uses_non_overlapping_horizon_samples(self):
        candles = sample_candles()
        trades, metrics = run_trend_backtest(candles, lookback=100, horizon=12)
        self.assertIn("signals", metrics)
        if not trades.empty:
            gaps = pd.to_datetime(trades["signal_time"]).diff().dropna()
            self.assertTrue((gaps >= pd.Timedelta(hours=12)).all())
            self.assertIn("strategy_return_pct", trades.columns)


if __name__ == "__main__":
    unittest.main()
