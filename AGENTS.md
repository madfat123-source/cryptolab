# CryptoLab agent instructions

Read docs/VISION.md and docs/PROJECT_STATE.md before substantial changes. These describe product direction and current handoff; proposed future features are not implemented requirements.

- Work in small, reviewable increments. Inspect existing code and git status before editing; preserve unrelated local work.
- Use Python 3.12 for the Windows environment. Check the interpreter and recreate only the project virtual environment if incompatible. Do not silently use Python 3.15 or compile dependencies as a workaround.
- Keep market data, analysis, strategy simulation and UI separate. Prefer simple deterministic baselines before complex models.
- Never introduce look-ahead bias: use closed candles, confirmed pivots and information available at signal time. Fit and tune on training data only; preserve out-of-sample evaluation.
- Treat quality scores as heuristics unless calibrated on independent data. Report fees, assumptions, sample sizes and uncertainty. Never promise profits.
- Run `python -m unittest discover -s tests` with the project interpreter and smoke-test relevant application flows. Add regression tests for fixes. Report observed results, not assumed success.
- Keep secrets out of git; use public data by default. No live orders, exchange credentials, leverage automation or external writes without explicit approval.
- Update docs/PROJECT_STATE.md after meaningful changes. Explain limitations, changed files, test commands and results. Ask before pushing or destructive actions; do not overwrite unrelated changes.
- Communicate with the owner in Russian; keep code identifiers and technical documentation clear.
