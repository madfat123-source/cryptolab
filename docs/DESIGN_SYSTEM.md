# Obsidian Quant design system

The written design handoff defines the product behavior. The provided HTML and
screens are visual references for the 7/5 overview, 5/7 editor, the chart
workspace and theme palette. The browser prototype has seven navigation items;
CryptoLab adds the separate market scenario requested in the migration.
Demo instruments, strategies, study results and trade records were excluded.

Tokens are centralized in cryptolab/ui/theme.py and applied in obsidian.css.
The chart uses the same tokens. Keep the native Streamlit layout and focusable
controls where practical. Background / surface pairs separate workspace and
panel; accent is reserved for selection and primary actions.

| Token | Dark | Light |
| --- | --- | --- |
| Background | #0B1017 | #F5F7FA |
| Surface | #151D28 | #FFFFFF |
| Navigation | #101722 | #EDF1F6 |
| Border | #293749 | #DCE3EB |
| Text | #E7EDF5 | #172334 |
| Muted | #A5B2C4 | #526174 |
| Accent | #69A7FA | #245FC2 |
| Selected | #20354E | #E0EBFC |
| On Accent | #101722 | #FFFFFF |
| Positive | #42C5A0 | #087F64 |
| Negative | #F27D87 | #B42339 |
| Warning | #E8B75D | #956000 |

Use system UI / Segoe UI; page titles 26/34, labels 12/16, body 14/20,
prices 32/40 and tabular metrical values 21/28. Use 8 px panels, 6 px
controls, compact spacing and visible focus. The sidebar widths are 208 px
and 56 px, the header is 56 px and the main gutter shrinks to 16 px at 1280.
The price and volume panes share a time axis. Plotly modebar tools replace the
prototype's independent drawing toolbar. Widths are responsive; Streamlit
defines the spacing of native table and form internals.

Only display intervals available from the current data provider. The drawing
tools decorate the current chart. Level shading begins at the confirmation time.
A table can scroll inside its grid. Avoid full-page horizontal scrolling.
