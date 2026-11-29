# UI architecture

| Route | v0.4 functionality and v0.5 additions |
| --- | --- |
| Overview | Bybit quote, Binance sparkline, current structure context and hypothetical plan |
| Chart | Closed candles, trend, confirmed pivots, zones, volume, templates and zone CSV |
| Strategies and models | Existing analytics catalog, parameter editor, chart preview and immutable versions |
| Research Lab | Original detector plus comparison, level reactions, quality bands/heatmap, equity, intervals, observations, CSV/JSON |
| Market scenario | Existing context, supporting/conflicting evidence and conditional zone observations |
| Trade journal | Locally saved hypothetical plans |
| Knowledge base | Searchable articles linked from controls and metrics |
| Settings | Theme, default risk and global structure, zone and context inputs |

The route remains in Streamlit session state. Shared values live separately from
widget keys, allowing a page to unmount without losing input. Model edits use an
isolated draft scope and leave navigation asks whether to save or discard.
The explicit test action copies the draft as an experiment profile and leaves
the editable draft available on return. Applying a saved configuration changes
workspace inputs; the user explicitly reloads structure.

chart_view.js listens for actual Plotly viewport changes and sends the latest
range to the server from the chart component. Plotly itself performs pan, zoom
and drawing. Ranges are keyed by pair and timeframe for the duration of the
session. The chart bridge and focus.js use testable DOM hooks because the
Streamlit API does not expose these interactions directly.

The experiment wizard separates data/time split, methodology and final review.
Each run has a UUID, title, model version/profile, source and ranges, configuration,
execution assumptions, status and recorded UTC launch time. After navigation,
select a previous completed run to restore its results. Download JSON and CSV
when the run needs to survive a new browser session. The baseline detector
keeps its latest result independently.

Use approved Streamlit widgets and a contextual help entry for new settings.
Use the explicit application state when data are missing, in progress, stale,
partial, insufficient, or too sparse to interpret.
