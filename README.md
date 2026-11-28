# CryptoLab

Local crypto market-structure dashboard built with Python, Streamlit, Plotly and Binance public market data.

## Features in v0.2

- BTCUSDT or another Binance spot pair; no API key required.
- 15m, 1h, 4h and 1d timeframe analysis.
- Configurable analysis window (default: 150 candles per timeframe).
- Three independently configurable pivot scales: Micro, Swing and Macro.
- Pivots require the configured number of candles to the right; unconfirmed pivots are not used.
- HH/HL versus LH/LL evidence across several recent confirmed highs and lows.
- Multi-timeframe agreement score with transparent timeframe weights.
- Candlestick chart with confirmed pivot markers.
- 60-second market-data cache and manual refresh.

## Windows quick start

1. Install Python 3.11 or newer from https://www.python.org/downloads/ . During setup, enable Add Python to PATH.
2. Install GitHub Desktop from https://desktop.github.com/ .
3. In GitHub Desktop choose File → Clone repository, select madfat123-source/cryptolab, and choose a local folder.
4. Open the cloned folder in File Explorer.
5. Double-click run.bat. On first launch it creates .venv, installs dependencies and starts the dashboard.
6. Open the local Streamlit address shown in the terminal (normally http://localhost:8501).

The first installation needs internet access. Later launches reuse the local environment, though run.bat checks requirements each time.

## Updating the app

When new code is pushed to GitHub:
1. Open GitHub Desktop.
2. Select the cryptolab repository.
3. Click Fetch origin, then Pull origin if offered.
4. Double-click run.bat again.

Run manually after first setup in PowerShell:

    .venv\Scripts\activate
    python -m streamlit run app.py

## Analysis notes

The structure score is not a probability of future price movement. It summarizes directional consistency in confirmed swing highs and lows. Multi-timeframe agreement counts the selected timeframes whose signed score supports the combined direction. Default timeframe weights are 15m=0.5, 1h=1.0, 4h=1.5 and 1d=2.0; these are starting assumptions, not optimized parameters.

The analysis window (number of candles) and pivot sensitivity (candles left/right) are separate settings. A pivot with right-side setting of 5 is only confirmed after five subsequent candles have completed. This confirmation delay is intentional and helps prevent look-ahead bias.

## Project structure

    cryptolab/
    ├── app.py
    ├── cryptolab/
    │   ├── __init__.py
    │   ├── analysis.py
    │   └── data.py
    ├── requirements.txt
    ├── run.bat
    └── README.md

## Disclaimer

For education and research only. This software does not provide investment advice or trading signals.
