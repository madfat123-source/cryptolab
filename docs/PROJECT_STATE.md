# Project handoff — 2026-11-29

## Current baseline — v0.5.0

CryptoLab uses Python, Streamlit and Plotly. Binance supplies public OHLCV and Bybit
supplies the independently refreshed BTC/USDT spot quote with rolling 24-hour change.
It provides multi-scale pivots, multi-timeframe trend agreement, heuristic trend
quality, support and resistance zones, market context and walk-forward model
comparison. The original trend-only study is still available.

## v0.5 Obsidian Quant

- app.py now routes eight workspace screens. cryptolab/ui contains the
  palette, routed panels, chart, local version and draft store, parameter
  definitions and knowledge articles. cryptolab/plan.py sizes hypothetical
  positions after fees and rejects Spot Long plans above available capital.
- The chart adds a volume pane and preserves user ranges by pair and interval
  across routes. Its templates switch presentation layers. Bybit pricing and
  Binance analysis are still independently refreshed.
- Research Lab keeps completed experiments in the current session, passes the
  full immutable version ID and configuration, and exports results and setup.
  Editor previews use the active snapshot and are identified as previews.
- The reference package was opened in Edge. The written handoff governs product
  behavior. The production navigation includes a dedicated scenario, the chart
  uses Plotly drawing tools, and only supported candle intervals are offered.

### Regression and remaining limits

Python 3.12.10, Streamlit 1.67.0 and Plotly 6.9.0 were used. Run
`.venv\Scripts\python.exe -m unittest discover -s tests` and `pip check`.
All 19 tests passed. The fixed 180-candle v0.4 fixture produced the same trend
(Uptrend, quality 93.3), the same five detector signals with 60.0% directional
accuracy, and equivalent trade, research and event row fingerprints.

The Windows Edge smoke harness (tests/browser_obsidian.py) started run.bat
on port 18503 and observed HTTP 200. It covered all eight routes, Dark and
Light, browser widths 1440 and 1280, the 208/56 px sidebar, chart volume and
fullscreen, Plotly zoom restore, the 420 px help drawer, Escape/focus return,
local theme/model/plan saves, editor configuration transfer, real BTCUSDT
research, the detector study and downloaded CSV/JSON payloads. The root
workspace had no horizontal overflow. Local screenshots are under
.cryptolab/qa/obsidian-v0.5/.

See UI_ARCHITECTURE.md and DESIGN_SYSTEM.md for the migration map and rendering
decisions. Native widget and table geometry can differ from the HTML. Chart
drawings and research results are session-local unless exported. The trade journal
contains saved plans. Timeframes 1m and 5m, execution records and new indicators
remain outside the implemented data and research capabilities.

## v0.4 implementation and verification

- app.py and cryptolab/data.py display the app version, Bybit quote and daily
  change. The ticker keeps its last successful snapshot during API errors.
- cryptolab/levels.py and cryptolab/market_context.py add bounded pivot
  clustering, zone scoring, confluence and price-location assessment.
  cryptolab/analysis.py vectorizes the existing unique-pivot check.
- cryptolab/research.py and cryptolab/research_ui.py add chronological
  walk-forward comparison, reaction events, quality bands, reports and
  CSV/JSON exports. README.md explains how to run them. docs/RESEARCH.md
  records the formulas, execution assumptions and statistical limitations.
- Python 3.12 unittest discovery passed all 13 tests. pip check passed.
  Streamlit started through run.bat and returned HTTP 200 at
  127.0.0.1:18502/_stcore/health. The temporary server was stopped.
- Bybit returned a live BTC/USDT spot quote and rolling 24-hour change.
  AppTest exercised positive, negative and flat colors and the stale-quote
  warning. The one-second browser cadence was not measured.
- BTCUSDT AppTest loaded Binance levels for 15m, 1h, 4h and 1d, rendered
  the market assessment, ran the original detector backtest and exposed CSV
  controls. Research Lab ran on 500 candles per timeframe with multi-timeframe
  context and a 12-candle comparison horizon. The 15m, 1h and 4h runs took
  6.55, 6.19 and 6.18 seconds respectively, including AppTest render. Each
  run had 27 non-overlapping comparison windows and 16, 23 and 18 level
  events respectively. These are smoke-test timings, as opposed to
  long-history benchmarks.

## Windows recovery

Python 3.12.10 x64 was already installed in the user's standard installation
directory. The previous project environment used Python 3.15.2, for which the
earlier pandas installation attempted a source build. The old environment was
renamed to the ignored .venv-python315-backup directory. The new .venv uses
Python 3.12.10 and pandas 2.3.3 from a Windows wheel.

run.bat validates Python 3.12, installs wheels and supports --setup-only.
.gitattributes preserves CRLF for the batch file, .gitignore excludes environment
backups, and README.md documents setup and recovery.

## Fixes and verification

- cryptolab/data.py aligns historical requests to the candle boundary and fixes
  the end time across pages. tests/test_data.py checks that two pages return
  1,500 closed candles when the request starts within an open hour.
- cryptolab/backtest.py and app.py accept exactly lookback + horizon candles.
  tests/test_backtest.py covers the minimum and asserts that the spacing test
  evaluates multiple directional signals.
- run.bat --setup-only returned 1 for the incompatible environment and 0
  after installing dependencies. The final environment passed pip check.
- .venv\Scripts\python.exe -m unittest discover -s tests passed all 5 tests.
- Headless startup via run.bat returned HTTP 200 and body ok at
  127.0.0.1:18502/_stcore/health. The temporary server was stopped.
- Binance BTCUSDT smoke test received 199 closed 1h candles from a live
  200-row request and 1,500 closed historical 1h candles. The 1h detector
  reported Sideways / transition. Streamlit AppTest loaded all four intervals,
  ran the historical test and found the CSV download button.
- With a 150-candle lookback, 12-candle horizon and 10 bps round-trip costs,
  the historical smoke test evaluated 72 signals with 54.17% directional
  accuracy and 50.00% wins after costs. This is one sample from a connectivity
  and functionality check.

## Limitations and next milestone

The studies use hypothetical execution. Slippage, funding, fills and sizing
remain outside the current model. Reaction event windows can overlap and
are excluded from compounded equity. Venue availability can vary by network
and region. Streamlit 1.67 emits deprecation warnings for use_container_width
in the dashboard. Local checks do not cover GitHub Actions.

Next, compare the exported quality bands and incremental model coverage on
larger predeclared samples, reserve an untouched Test period, and measure
runtime for 5,000 candles before optimizing. Wilson intervals are descriptive
and dependent market observations warrant further uncertainty analysis.
