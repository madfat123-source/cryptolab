# Research methodology

## Price zones

CryptoLab finds confirmed Micro, Swing and Macro highs and lows on each series of closed Binance candles. Confirmation occurs at the close of the final right-hand candle. A physical pivot (candle index and high/low side) contributes once, with the earliest confirmation and strongest scale available in the current snapshot.

The algorithm sorts pivot prices and greedily groups them around the lowest price in each cluster. The maximum span from that anchor is ATR times the configured multiplier or the chosen percentage of the anchor. The default is 0.5 ATR. A cluster requires at least two distinct pivots. Equal prices receive a narrow band. The center is the midpoint between bounds. The current geometry is displayed from the last required pivot confirmation, as a projection of the current snapshot. It can change at the next recalculation.

A candle intersects a zone when its high/low range overlaps the zone. A counted touch needs a previous close outside the zone and at least one full intervening candle without overlap. Reactions use only touches after the geometry is available and windows that have fully elapsed. Favorable and adverse excursions use highs and lows after the touch, relative to its close. Percentages for level summaries use the zone center. ATR units for current zone summaries use the ATR of the current snapshot.

Zones below price are support candidates and zones above price are resistance candidates. The first observed approach supplies the original side, with pivot type majority as a fallback. A crossing flags a possible reversal. Restoring active status on the new side requires a completed reaction with favorable excursion greater than adverse excursion and no adverse close through the zone. Two consecutive breached reactions in an unconfirmed reversal mark it inactive. Overlapping bands from different timeframes are annotated with their union, their distinct timeframe count and the sum of timeframe weights.

## Quality and market context

Level Quality is the weighted mean of five components on a 0 to 100 scale:

| Component | Default weight | Formula |
| --- | ---: | --- |
| Touch score | 0.25 | 100 times touches divided by five, capped at 100 |
| Reaction strength | 0.30 | 100 times the positive difference between mean favorable and adverse excursions divided by two ATR, capped at 100 |
| Recency | 0.15 | 100 times two to the power of negative candle age divided by half-life |
| Structural importance | 0.15 | 100 times average strongest pivot rank divided by three. Micro is 1, Swing is 2, Macro is 3. |
| Integrity | 0.15 | Percentage of complete touch windows with no adverse close through the far boundary. Inactive zones receive zero. |

Missing reaction and recency evidence contribute zero. Missing ATR prevents ATR clustering and yields zero reaction-strength points in percentage mode. Zero total weight yields zero quality.

Location uses distances to the nearest active zone boundaries. The default significance threshold is 25, proximity is 0.75 ATR, and required room is 1.5 ATR. Classification priority is conflicting timeframe directions, inside a key zone, approaching an obstacle in the trend direction, pullback with adequate room, then neutral structure with two bounds (a range hypothesis). Other states yield insufficient evidence. A directional Location Quality calculation multiplies the relevant zone quality by proximity decay (one minus distance divided by proximity, floored at zero) and the opposite-zone room fraction capped at one. An inside-zone or blocked context receives zero location points. Market Context Score blends trend and location 60:40 by default. Missing location evidence leaves the score unavailable.

## Historical evaluation

Research Lab creates every zone and trend from the candles available at that evaluation time. Other timeframes are synchronized by candle close and contribute only after the configured warm-up. Development, Validation and Test are chronological (60/20/20 by default). Observations may use earlier candles for warm-up. Event and return windows must end within their own period. Parameter selection should use Development and Validation only.

The model comparison uses a common grid spaced by the forward horizon. It includes Trend Only, Location Only, Trend + Location, Trend + Location + Level Quality, Full Market Context, and always-long, always-short and momentum baselines. With multi-timeframe context enabled, Full Market Context requires cross-timeframe zone confluence. Return evaluation uses either next open or illustrative signal close to the end-of-horizon close, minus the configured round-trip fees. Signal coverage uses all candidate windows. Directional accuracy and win rates use evaluated signals. The illustrative equity curve applies one full-balance return per accepted observation, floors the equity multiplier at zero and includes fees. It has no funding, slippage, order fills or sizing model.

Level reaction observations take the highest-quality eligible zone after an outside candle and freeze that zone and ATR before the encounter candle. An encounter close beyond the break barrier counts as Break. Otherwise, evaluate the following candles for the first target or barrier. A bar that reaches both is Ambiguous. Ambiguous events are excluded from the denominator for bounce, break and unresolved rates. MFE and MAE use the entire evaluation window and the encounter close. Reaction windows can overlap and are never compounded into equity.

Quality tables use five mutually exclusive 20-point bands including exactly 100 in the last band. Wilson intervals are descriptive. Small samples, related timeframes, time dependence, selection effects and repeated experiments limit inference. There is no automatic parameter optimization or probability calibration. Timeframe reports can use different candle periods. Compare the exported date ranges and configuration before drawing conclusions.

## Running locally

Launch run.bat, choose BTCUSDT, and click Update market structure. On Research Lab, select the research timeframe and use the default 500 candles for a first run. Model comparison, level reactions and the configuration export are available after the run completes.
