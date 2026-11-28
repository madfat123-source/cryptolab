# CryptoLab

Local crypto market-structure research dashboard built with Python, Streamlit, Plotly and Binance public market data.

## v0.3: trend quality and detector backtest

- Multi-scale pivots (Micro / Swing / Macro) with configurable left/right confirmation.
- Trend quality score combines structural directional strength, agreement between pivot scales and amount of available pivot evidence.
- Multi-timeframe agreement and overall quality.
- Walk-forward detector backtest on historical closed candles.
- Non-overlapping forward evaluation windows, configurable horizon and round-trip fee assumption.
- Directional accuracy, win rate after costs, average return, compounded return, max drawdown and profit factor.
- CSV export of every evaluated signal.

Quality is a heuristic evidence score, not a probability. The backtest evaluates whether the trend detector direction aligned with the subsequent price move. It is not yet a full strategy simulator. Future strategy backtests should add explicit entry/exit rules, stop loss, position sizing, slippage, funding and execution assumptions.

## Windows quick start

1. Install Python 3.11+ and ensure python works in Command Prompt (python --version).
2. Clone madfat123-source/cryptolab using GitHub Desktop.
3. Double-click run.bat in the cloned folder.
4. Open http://localhost:8501.

run.bat creates .venv using python -m venv (not the optional Windows py launcher), installs dependencies and launches Streamlit using the virtual environment explicit Python path.

## Updating

In GitHub Desktop select the repository, click Fetch origin, then Pull origin. Stop the running app with Ctrl+C in its terminal and run run.bat again.

## Python PATH troubleshooting

Open Command Prompt and run:

    python --version
    where python

If python --version works, the launcher should work. If it does not, repair Python via Windows Settings → Apps → Installed apps → Python → Modify, enable Add Python to environment variables / PATH (wording depends on installer), then close and reopen GitHub Desktop. You can also reinstall from python.org and select Add python.exe to PATH.

If a .venv folder was created incorrectly, close the app, delete only the project's .venv folder, and launch run.bat again. Do not delete project files.

## Analysis notes

A pivot at candle t is confirmed only after the configured number of subsequent candles have closed. The backtest evaluates a signal at candle close and measures close-to-close return after the chosen horizon. Samples are spaced by the horizon to avoid overlapping outcome windows. The test excludes sideways / transition signals and can filter low-quality signals.

Results depend on sample period, market regime, fees and parameters. Use out-of-sample periods and avoid optimizing on the same history used to report performance.

## Disclaimer

For education and research only. This software does not provide investment advice or live trading signals.
