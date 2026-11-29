# CryptoLab architecture

Streamlit is the application runtime. app.py renders the shell and chooses one
page per rerun. The data and analytics modules continue to be called directly
from Python. No API server, trade gateway, process manager or frontend build is
needed.

| Layer | Modules | Responsibilities |
| --- | --- | --- |
| Public market data | cryptolab/data.py | Bybit spot quotes and Binance closed OHLCV |
| Analytics | analysis.py, levels.py, market_context.py | Confirmed pivots, structure, zones and context |
| Studies | backtest.py, research.py | Walk-forward observations, chronological splits and metrics |
| Plan arithmetic | plan.py | Hypothetical size and expenses, with Spot Long capital validation |
| Presentation | app.py, cryptolab/ui/, research_ui.py | Navigation, controls, figures, reports and contextual help |
| Local state | cryptolab/ui/storage.py | Preferences, immutable model configurations and draft plans |

The overview market snapshot is refreshed explicitly. The quote fragment
refreshes independently. Chart presentation reads the snapshot and never
changes the zone or trend calculations. Research fetches closed candles and
uses the same engines as the previous release. A copied model configuration can
set the trend/context blend; the original research inputs and defaults still
produce the same regression fixture.

## Extending the application

1. Add a model or feature as a deterministic engine function. Keep timestamp
   availability explicit and add a regression fixture before wiring the UI.
2. Register the model in cryptolab/ui/models.py, distinguish its type
   (feature, detector, model, strategy or experiment), and map its immutable
   configuration into engine arguments. Add a strategy only when its
   execution assumptions and inputs are available.
3. Add visual layers through cryptolab/ui/chart.py. Give each layer a label and
   keep its visibility separate from model/evaluation settings.
4. Put a new study in the research engine with a fixed configuration, time
   partitioning, declared costs and provenance. Extend the experiment wizard
   and exports with its inputs, observations and metrics.
5. Give each analytical metric units, a denominator and missing-data behavior.
   Add an article in cryptolab/ui/knowledge.py when a concept needs explanation.

Preferences, versions and drafts are local JSON files under .cryptolab/ by
default. CRYPTOLAB_STATE_DIR can opt into a separate directory for test runs.
Research results and chart ranges live in the browser's Streamlit session.
Use CSV/JSON to retain a study across server restarts.
