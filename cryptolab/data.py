"""Public market data access."""
from __future__ import annotations

import requests
import pandas as pd
import streamlit as st

BINANCE_KLINES_URL = "https://api.binance.com/api/v3/klines"
INTERVALS = {"15m": "15m", "1h": "1h", "4h": "4h", "1d": "1d"}


@st.cache_data(ttl=60, show_spinner=False)
def fetch_ohlcv(symbol: str, interval: str, limit: int = 500) -> pd.DataFrame:
    """Fetch only fully closed OHLCV candles from Binance public REST API."""
    if interval not in INTERVALS:
        raise ValueError(f"Unsupported interval: {interval}")

    response = requests.get(
        BINANCE_KLINES_URL,
        params={
            "symbol": symbol.upper(),
            "interval": interval,
            "limit": min(max(int(limit), 50), 1000),
        },
        timeout=15,
    )
    response.raise_for_status()
    rows = response.json()
    columns = [
        "open_time", "open", "high", "low", "close", "volume", "close_time",
        "quote_asset_volume", "number_of_trades", "taker_buy_base_volume",
        "taker_buy_quote_volume", "ignore",
    ]
    frame = pd.DataFrame(rows, columns=columns)
    if frame.empty:
        raise ValueError("Binance returned no candles. Check the symbol and try again.")

    # Binance includes the currently forming candle in its response.
    # Exclude it so neither pivots nor trend scores use unfinished data.
    now_ms = int(pd.Timestamp.now(tz="UTC").timestamp() * 1000)
    frame["close_time"] = pd.to_numeric(frame["close_time"], errors="coerce")
    frame = frame[frame["close_time"] < now_ms].copy()
    if frame.empty:
        raise ValueError("No fully closed candles returned yet. Please retry shortly.")

    frame["time"] = pd.to_datetime(frame["open_time"], unit="ms", utc=True)
    for col in ["open", "high", "low", "close", "volume"]:
        frame[col] = pd.to_numeric(frame[col], errors="coerce")
    return frame[["time", "open", "high", "low", "close", "volume"]].dropna().reset_index(drop=True)
