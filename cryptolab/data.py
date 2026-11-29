"""Public spot quotes and OHLCV data."""
from __future__ import annotations
import time
from math import isfinite
import requests
import pandas as pd
import streamlit as st

BINANCE_KLINES_URL = "https://api.binance.com/api/v3/klines"
BYBIT_TICKER_URL = "https://api.bybit.com/v5/market/tickers"
INTERVALS = {"15m": "15m", "1h": "1h", "4h": "4h", "1d": "1d"}


@st.cache_data(ttl=1, show_spinner=False)
def fetch_btc_quote(symbol: str = "BTCUSDT") -> tuple[float, float]:
    """Return the Bybit spot price in quote currency and the rolling 24h change."""
    response = requests.get(BYBIT_TICKER_URL, params={"category": "spot", "symbol": symbol}, timeout=2)
    response.raise_for_status()
    try:
        payload = response.json()
        if payload["retCode"] != 0:
            raise ValueError("Bybit returned a ticker error.")
        ticker = payload["result"]["list"][0]
        price = float(ticker["lastPrice"])
        change_pct = float(ticker["price24hPcnt"]) * 100
    except (KeyError, IndexError, TypeError, ValueError) as exc:
        raise ValueError("Invalid Bybit ticker response.") from exc
    if not isfinite(price) or price <= 0 or not isfinite(change_pct):
        raise ValueError("Invalid Bybit ticker values.")
    return price, change_pct

def _normalise_klines(rows: list) -> pd.DataFrame:
    columns = ["open_time", "open", "high", "low", "close", "volume", "close_time",
        "quote_asset_volume", "number_of_trades", "taker_buy_base_volume", "taker_buy_quote_volume", "ignore"]
    frame = pd.DataFrame(rows, columns=columns)
    if frame.empty:
        return pd.DataFrame(columns=["time", "open", "high", "low", "close", "volume"])
    now_ms = int(pd.Timestamp.now(tz="UTC").timestamp() * 1000)
    frame["close_time"] = pd.to_numeric(frame["close_time"], errors="coerce")
    frame = frame[frame["close_time"] < now_ms].copy()
    frame["time"] = pd.to_datetime(frame["open_time"], unit="ms", utc=True)
    for col in ["open", "high", "low", "close", "volume"]:
        frame[col] = pd.to_numeric(frame[col], errors="coerce")
    return frame[["time", "open", "high", "low", "close", "volume"]].dropna().reset_index(drop=True)

@st.cache_data(ttl=60, show_spinner=False)
def fetch_ohlcv(symbol: str, interval: str, limit: int = 500) -> pd.DataFrame:
    if interval not in INTERVALS:
        raise ValueError(f"Unsupported interval: {interval}")
    response = requests.get(BINANCE_KLINES_URL, params={
        "symbol": symbol.upper(), "interval": interval, "limit": min(max(int(limit), 50), 1000)
    }, timeout=20)
    response.raise_for_status()
    frame = _normalise_klines(response.json())
    if frame.empty:
        raise ValueError("No fully closed candles returned.")
    return frame

@st.cache_data(ttl=3600, show_spinner=False)
def fetch_historical_ohlcv(symbol: str, interval: str, candles: int = 1500) -> pd.DataFrame:
    """Download up to 5000 closed candles using Binance REST pagination."""
    if interval not in INTERVALS:
        raise ValueError(f"Unsupported interval: {interval}")
    target = min(max(int(candles), 100), 5000)
    interval_ms = {"15m": 900000, "1h": 3600000, "4h": 14400000, "1d": 86400000}[interval]
    current_open = int(time.time() * 1000) // interval_ms * interval_ms
    start_time = current_open - target * interval_ms
    all_rows = []
    while len(all_rows) < target:
        batch_size = min(1000, target - len(all_rows))
        response = requests.get(BINANCE_KLINES_URL, params={
            "symbol": symbol.upper(), "interval": interval, "limit": batch_size,
            "startTime": start_time, "endTime": current_open - 1,
        }, timeout=25)
        response.raise_for_status()
        batch = response.json()
        if not batch:
            break
        all_rows.extend(batch)
        start_time = int(batch[-1][0]) + interval_ms
        if len(batch) < batch_size:
            break
    frame = _normalise_klines(all_rows)
    frame = frame.drop_duplicates(subset=["time"]).sort_values("time").reset_index(drop=True)
    if frame.empty:
        raise ValueError("No fully closed historical candles returned.")
    return frame.tail(target).reset_index(drop=True)
