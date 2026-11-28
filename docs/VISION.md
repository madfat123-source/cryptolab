# CryptoLab — product vision (draft v0.1)

## Mission
Build a local, extensible crypto research laboratory that turns market observations into explicit, testable hypotheses and, eventually, rigorously evaluated systematic strategies. The initial focus is intraday crypto, with Bitcoin as the first research instrument. The owner learns discretionary trading and quantitative research in parallel with development.

## Desired end state
A single workspace for market structure, multi-timeframe context, volume and derivatives data where available, hypothesis formulation, feature research, historical simulation, risk analysis and paper trading. A researcher should be able to inspect why a signal exists, reproduce an experiment, compare against baselines and decide whether evidence supports deploying a strategy. Live execution is a separate, optional future decision, not a current commitment.

## Principles
1. Evidence over intuition: translate ideas into explicit rules and falsifiable hypotheses.
2. Explainability over black boxes: show inputs, reasons, uncertainty and conflicting evidence.
3. No future information: enforce causal timestamps, closed candles, confirmation delays and honest simulation.
4. Robustness over attractive backtests: include costs, execution assumptions, independent test periods, regime changes and sensitivity analysis.
5. Risk before return: track drawdown, exposure, position sizing and adverse scenarios; win rate alone is not success.
6. Reproducibility: record data source, time range, configuration, code version and experiment results.
7. Incremental complexity: market structure first, then levels and breakouts, volume/indicators, strategies and risk, statistical models, and only then more sophisticated ML if justified.
8. Local-first, accessible and modular: use public/free resources where practical, avoid unnecessary infrastructure, and keep the interface understandable.
9. Human oversight: research and paper trading first. Never assume a model guarantees profitability.

## Proposed evolution
A. Reliable local startup and tests; market structure and detector evaluation.
B. Support/resistance, breakout/retest detection; configurable rules and labeled examples.
C. Volume, volatility, indicators and market regime features; compare incremental predictive value.
D. Full strategy simulator: explicit entries/exits, next-tradable-price assumptions, fees, slippage, sizing and risk; benchmark and walk-forward evaluation.
E. Quant research: datasets, statistical baselines, feature evaluation, out-of-sample calibration, experiment registry.
F. Paper trading and monitoring; optional later execution only after separate approval and validation.

This is a working draft for discussion with the owner. Exact UI, metrics, data providers, deployment and execution decisions remain open.
