import unittest
from unittest.mock import Mock, patch

from cryptolab.data import BYBIT_TICKER_URL, fetch_btc_quote, fetch_historical_ohlcv


class BitcoinQuoteTests(unittest.TestCase):
    @patch("cryptolab.data.requests.get")
    def test_loads_spot_price_and_converts_24h_change_to_percent(self, get):
        get.return_value.json.return_value = {
            "retCode": 0, "result": {"list": [{"lastPrice": "95000.25", "price24hPcnt": "-0.0125"}]}
        }
        self.assertEqual(fetch_btc_quote.__wrapped__(), (95000.25, -1.25))
        get.assert_called_once_with(BYBIT_TICKER_URL, params={"category": "spot", "symbol": "BTCUSDT"}, timeout=2)

    @patch("cryptolab.data.requests.get")
    def test_rejects_api_errors_empty_results_and_invalid_numbers(self, get):
        for payload in (
            {"retCode": 10001},
            {"retCode": 0, "result": {"list": []}},
            {"retCode": 0, "result": {"list": [{"lastPrice": "95000", "price24hPcnt": "NaN"}]}},
        ):
            with self.subTest(payload=payload):
                get.return_value.json.return_value = payload
                with self.assertRaises(ValueError):
                    fetch_btc_quote.__wrapped__()


class HistoricalDataTests(unittest.TestCase):
    def test_pagination_requests_full_window_of_closed_candles(self):
        interval_ms = 3_600_000
        current_open = 480_000 * interval_ms

        def get(url, *, params, timeout):
            self.assertEqual(params["endTime"], current_open - 1)
            times = range(params["startTime"], params["endTime"], interval_ms)
            rows = [
                [t, "10", "12", "9", "11", "2", t + interval_ms - 1, 0, 0, 0, 0, 0]
                for t in list(times)[:params["limit"]]
            ]
            return Mock(**{"json.return_value": rows})

        with patch("cryptolab.data.time.time", return_value=current_open / 1000 + 30), \
             patch("cryptolab.data.requests.get", side_effect=get) as request:
            candles = fetch_historical_ohlcv.__wrapped__("BTCUSDT", "1h", 1500)

        self.assertEqual(request.call_count, 2)
        self.assertEqual(len(candles), 1500)
        self.assertEqual(candles["time"].iloc[-1].timestamp() * 1000, current_open - interval_ms)
