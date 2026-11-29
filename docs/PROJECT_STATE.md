# Project handoff — 2026-11-29

## Current baseline

CryptoLab v0.3 uses Python, Streamlit and Plotly with Binance public OHLCV.
It provides multi-scale pivots, multi-timeframe trend agreement, heuristic trend
quality, historical detector evaluation and CSV export. The detector study uses
closed candles and close-to-close forward returns with an assumed round-trip fee.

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

The dashboard now polls the Binance BTC/USDT spot quote in a separate
one-second Streamlit fragment. A failed request leaves the last received price
visible with a warning. The Update market structure button explicitly reloads
closed candles and calculates pivots and trends for the selected settings.
The session keeps the result across reruns while those settings match.

The change touches app.py, cryptolab/data.py and tests/test_data.py.
Python 3.12 unittest discovery passed all 6 tests. A live Binance request
returned a positive spot quote. AppTest with mocked data verified the quote,
manual analysis, result retention and warning on a quote failure. Browser
timer cadence was not measured.

The backtest is a detector event study with hypothetical close-to-close
execution. Slippage, funding, fills and sizing remain outside the current
model. Binance availability depends on network and region. Streamlit 1.67
emits deprecation warnings for use_container_width. The GitHub Actions
workflow has not been run as part of local verification.

Next, evaluate trend quality by score bucket, timeframe and horizon with
reported sample sizes and costs, using an untouched out-of-sample period.
