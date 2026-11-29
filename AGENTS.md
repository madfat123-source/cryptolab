# CryptoLab agent instructions

Read docs/VISION.md and docs/PROJECT_STATE.md before substantial changes. These describe product direction and current handoff; proposed future features are not implemented requirements.

- Work in small, reviewable increments. Inspect existing code and git status before editing; preserve unrelated local work.
- Use Python 3.12 for the Windows environment. Check the interpreter and recreate only the project virtual environment if incompatible. Do not silently use Python 3.15 or compile dependencies as a workaround.
- Keep market data, analysis, strategy simulation and UI separate. Prefer simple deterministic baselines before complex models.
- Never introduce look-ahead bias: use closed candles, confirmed pivots and information available at signal time. Fit and tune on training data only; preserve out-of-sample evaluation.
- Treat quality scores as heuristics unless calibrated on independent data. Report fees, assumptions, sample sizes and uncertainty. Never promise profits.
- Run `python -m unittest discover -s tests` with the project interpreter and smoke-test relevant application flows. Add regression tests for fixes. Report observed results, not assumed success.
- Keep secrets and local user data out of Git. Use public data by default. Live orders, exchange credentials, leverage automation and other external writes require explicit approval.
- Follow the Obsidian Quant design system and reuse the presentation components in `cryptolab/ui`. Register each new parameter and explain significant analytical metrics through contextual help and the knowledge base.
- Add automated tests for functional changes, preserve reproducible historical experiments, and verify Windows application flows locally before publishing.
- Update README.md, docs/PROJECT_STATE.md and docs/CHANGELOG.md after functional changes. Record limitations, changed files, test commands and observed results.
- Commit and push verified CryptoLab changes to the configured remote as part of delivery. The owner authorizes routine fast-forward pushes. Never force-push, rewrite history, delete remote branches, publish unfinished changes to main, or commit secrets, user data or large market datasets. Stop and report conflicts, failing tests or branch protection. Ask before destructive actions and preserve unrelated local work.
- Communicate with the owner in Russian; keep code identifiers and technical documentation clear.
