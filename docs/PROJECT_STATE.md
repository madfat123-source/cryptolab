# Project handoff — 2026-11-29

## Current baseline
README describes v0.3: Python/Streamlit/Plotly, Binance public OHLCV, configurable multi-scale pivots, multi-timeframe trend agreement and heuristic quality, historical trend detector evaluation and CSV export. Inspect actual source before relying on details. Detector evaluation is not a full execution simulator.

## Observed Windows issue
The launcher found Python 3.15 in the local installation directory and created .venv, but pandas 2.3.3 downloaded a source archive and failed during Meson metadata generation because Visual Studio tooling was absent. The owner reports downloading Python 3.12; installation and availability are not yet verified.

## First Codex task
1. Inspect git status, run.bat, requirements, existing tests and installed interpreters.
2. Verify Python 3.12 is available; if not, request permission or guide installation.
3. Make launcher prefer Python 3.12 and reject incompatible existing environments. Recreate only .venv as needed, with owner approval if necessary. Avoid unnecessary compiler installation.
4. Install dependencies, run unit tests, start Streamlit, verify local HTTP response, and smoke-test public market data, trend analysis and backtest where possible.
5. Add regression coverage where practical, update README and this handoff with observed results. Report blockers and propose a commit. Do not push without approval.

## Next research milestone
After reliable startup, evaluate trend quality by score buckets, timeframes and forward horizons, report sample sizes and costs, and reserve independent periods. Then discuss support/resistance and breakout definitions with the owner.

## Verification status
Local Windows startup and test results have not been independently verified by the chat assistant. GitHub changes are not evidence of local success.
