# CryptoLab

Local crypto market research dashboard built with Python and Streamlit. Binance supplies candles and Bybit supplies the Bitcoin spot quote.

## v0.5: Obsidian Quant

- **Обзор** shows the live quote, rolling 24-hour change, a Binance close sparkline, the market scenario and the hypothetical trade-plan calculator.
- Use **Обновить структуру** to analyse closed candles. **График** has price, volume, selectable pivot and zone layers, templates, zoom and fullscreen. Pair, interval and chart ranges survive navigation within the session.
- **Стратегии и модели** lists the existing analytics. Edit a draft, save a new immutable version, apply a version to the workspace or pass its configuration to the experiment wizard in **Research Lab**.
- In **Research Lab**, configure the history, methodology and execution assumption in order. Start the comparison on the final step. Use the **Детектор тренда** tab for the original detector study. Results survive navigation in the current session.
- Use **?** beside a setting to open contextual help. Search **База знаний** for definitions. Switch the theme from the header or **Настройки**.
- Preferences, model versions and trade-plan drafts are stored locally in the ignored `.cryptolab/` directory. Experiment results can be saved separately via CSV and JSON export.

See [architecture](docs/ARCHITECTURE.md), the [UI map](docs/UI_ARCHITECTURE.md), [design tokens](docs/DESIGN_SYSTEM.md) and the [parameter registry](docs/PARAMETER_REGISTRY.md).

## v0.4: price zones and historical research

- In **Live market structure**, choose timeframes and click **Update market structure**. Use **Support & resistance settings** to configure clustering and **Chart overlays** to filter zones and pivot markers.
- **Market assessment** shows the trend, nearby zones, price distances and conflicting evidence for the selected chart. Download the zone table as CSV.
- In **Research Lab**, choose a timeframe, history and execution assumption, then click **Run research comparison**. Compare models and level reactions by chronological period. Download observations, event data, model metrics and the experiment configuration.
- **Trend detector backtest** remains available for the existing detector study.

See [Research methodology](docs/RESEARCH.md) for the zone rules, quality formulas and evaluation limitations.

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

1. Install 64-bit Python 3.12 with pip.
2. Clone madfat123-source/cryptolab using GitHub Desktop.
3. Double-click run.bat in the cloned folder.
4. Open http://localhost:8501.

`run.bat` checks that `.venv` uses Python 3.12. When creating it, the launcher checks `py -3.12`, standard Python 3.12 installation folders, and `python` on PATH. It installs wheel packages and starts Streamlit using the project interpreter.

To install dependencies and run the tests from Command Prompt:

    run.bat --setup-only
    .venv\Scripts\python.exe -m unittest discover -s tests

Optional Windows browser smoke test (Microsoft Edge and public exchange access required):

    .venv\Scripts\python.exe -m pip install playwright
    .venv\Scripts\python.exe -X utf8 tests\browser_obsidian.py

The browser test uses a separate local port and isolated preferences. It saves screenshots in `.cryptolab/qa/obsidian-v0.5/`.

## Updating

In GitHub Desktop select the repository, click Fetch origin, then Pull origin. Stop the running app with Ctrl+C in its terminal and run run.bat again.

## Python PATH troubleshooting

Open Command Prompt and run:

    py -3.12 --version
    python --version
    where python

If neither command finds Python 3.12 and the launcher cannot find it in a standard installation folder, repair the Python 3.12 installation and enable the Python launcher or add Python 3.12 to PATH. Reopen your terminal after changing PATH.

If `.venv` is incomplete or uses a different Python version, close the app, rename the project's `.venv` folder to `.venv-backup`, and run `run.bat` again. If that backup name is taken, use a unique name matching `.venv-*-backup`.

## Analysis notes

The Bitcoin spot quote (BTC/USDT on Bybit) and rolling 24-hour change refresh every second while the app is open.
Click **Update market structure** after selecting the pair, timeframes and pivot settings.

A pivot at candle t is confirmed only after the configured number of subsequent candles have closed. The backtest evaluates a signal at candle close and measures close-to-close return after the chosen horizon. Samples are spaced by the horizon to avoid overlapping outcome windows. The test excludes sideways / transition signals and can filter low-quality signals.

Results depend on sample period, market regime, fees and parameters. Use out-of-sample periods and avoid optimizing on the same history used to report performance.

## Disclaimer

For education and research only. This software does not provide investment advice or live trading signals.
