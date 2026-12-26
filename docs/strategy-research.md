# Strategy Research Protocol

## 1. Purpose

This stage converts observable market characteristics into explicit, falsifiable research hypotheses. A hypothesis is not accepted merely because an in-sample return looks attractive. Every experiment must state its rationale, signal availability, execution convention, target, benchmark, sample requirements, and rejection criteria.

No buy/sell instruction or live-trading capability is produced in this stage.

## 2. Point-in-time and execution convention

### Signal timestamp

- Daily ETF features for date T use data through the close of T and earlier observations only.
- A signal based on date T is considered available after the close of T.
- The earliest reference execution price is the next available ETF trading observation's open, not the close of T.
- A signal may not use any feature from T+1 or later.
- Same-date cross-sectional ranks are available only after the date-T cross-section has been assembled. They are not executable at the already-known date-T close.

### Forward-return labels

For ETF observation sequence i, let i+1 be the next available trading observation and i+h the h-th subsequent observation. For horizon h in 1, 5, 20, and 60:

forward_return_h = close[i+h] / open[i+1] - 1

This represents the return from the next-observation open to the close of the h-th subsequent observation. It is a research label, not a guaranteed fill price. Stage 5 will add execution constraints, spread, commissions and slippage.

A label is null if the next open or horizon close is unavailable, invalid, or non-positive. Do not bridge missing ETF observations or use calendar-day offsets.

### Valuation timing

The source publication timestamp for PE/PB/PS is not recorded in the current data. Until source availability is verified, valuation features used as predictors must be lagged by at least one ETF trading observation. Same-date valuation may be used for descriptive analysis only, not as an assumed tradable signal.

### Universe and bias

- The tracked universe is the current filtered ETF representative set, not all listed ETFs.
- Historical membership is not point-in-time and introduces survivorship/membership bias.
- Do not use current scale as a historical filter or backfill it into past dates.
- Results must disclose that current-universe historical research is exploratory and not a survivorship-bias-free estimate.

## 3. Baselines and controls

Every cross-sectional experiment reports:
1. Equal-weight average forward return of all tracked ETFs with valid labels on the date (tracked-universe market baseline).
2. Median forward return of that same valid cross-section.
3. A simple 20-day momentum baseline: equal-weight top 20% of valid ETFs by date-T return_20d_rank.
4. Where relevant, the bottom 20% group and top-minus-bottom spread as a descriptive cross-sectional contrast. This spread is not automatically treated as an executable long-short strategy.

Compare group returns on the same dates and use the same valid-label denominator. Report both daily cross-sectional statistics and date-aggregated results.

## 4. Candidate signal definitions

Predictors are date-T features unless explicitly lagged. The initial hypothesis catalogue is in research/hypotheses.json.

### Momentum and persistence
- Multi-period returns and full tracked-universe ranks: 5/20/60/120/250 observations.
- 20-day rank change over five ETF observations: previous rank minus current rank; positive means improving.
- Top-quintile persistence: number of the latest 20 market dates where 20-day return rank was in the top 20% of valid tracked ETFs.
- Momentum hypotheses test forward returns after T+1 open, not contemporaneous returns.

### Short-term reversal
- Use date-T 1-day return percentile/rank or extreme-return groups.
- Test subsequent 1/5-day forward returns separately from momentum horizons.
- Do not define extremes using future or full-sample thresholds; thresholds must be date-local cross-sectional ranks or trailing-only statistics.

### Market regime
- Use date-T trend state, risk state, breadth, and return distribution.
- Test whether signal performance differs by regime; do not treat the descriptive state label as a forecast.

### Risk
- Use realized volatility, downside volatility, drawdown and liquidity features known by T close.
- Evaluate whether risk filters alter forward-return dispersion, drawdown proxies, and risk-adjusted results. Lower historical volatility is not assumed to imply higher future returns.

### Valuation
- Use lagged index PE/PB/PS percentile and 20-day change.
- Valuation belongs to the tracking index, not the ETF itself.
- Test valuation as a conditioning variable or interaction with momentum, not as an unqualified standalone buy/sell threshold.

## 5. Evaluation metrics

For each horizon and signal/group:
- valid ETF/date sample counts;
- mean and median forward return;
- positive-return hit ratio;
- p10/p25/p75/p90 of forward returns;
- cross-sectional rank IC (Spearman) where the sample is sufficient;
- top-minus-bottom group spread where applicable;
- date coverage and missing-label rate.

Do not claim statistical significance from a single pooled observation set. Report date-level variation and sample counts. Formal confidence intervals, multiple-testing controls, walk-forward and sample-out validation are handled in stages 6 and 7 as appropriate.

## 6. Experiment acceptance and rejection

A hypothesis must specify:
- expected direction and economic rationale;
- predictor fields and exact lag;
- target horizon and forward-return formula;
- baseline/control;
- minimum valid sample and coverage;
- primary metric and secondary diagnostics;
- what result would support, weaken, or reject the hypothesis;
- known bias and implementation caveats.

Reject or defer an experiment if it requires unavailable data, same-close execution, future information, undocumented thresholds, or a changing sample denominator that cannot be reconciled.

A promising exploratory result is only a candidate for later validation. It is not an accepted strategy until robustness and sample-out tests pass.

## 7. Research data and traceability

- Hypothesis definitions: research/hypotheses.json.
- Schema: schemas/research-hypotheses.schema.json.
- Every experiment result added later must record hypothesis ID, code version, data/feature version, configuration, date range, signal timestamp, execution convention, benchmark and metrics.
- Preserve failed and inconclusive experiments; do not retain only favorable results.

## 8. Exploratory signal-study outputs

The first screening pipeline writes:
- `data/research/signal_study/summary.json`: daily cross-sectional rank IC, top/bottom quintile returns, same-date market baseline and equal-date-weighted summary for the registered continuous predictors.
- `data/research/signal_study/market_states.json`: momentum top-quintile results grouped by the date-T market-state label.
- `data/research/signal_study/risk_filters.json`: risk filters applied only inside the date-T momentum top quintile, compared with the unfiltered momentum group and same-date market baseline.
- `data/research/signal_study/definitions.json`: execution/label definition, sample rules, configuration and limitations.

Daily cross-sections require at least 30 valid predictor/forward-label pairs. Top and bottom groups use 20% of the valid same-date cross-section, with deterministic ETF-code tie breaking. Summary metrics average valid dates equally rather than allowing larger cross-sections to dominate. Spearman rank IC is computed from average ranks for ties.

These are exploratory predictive associations only. They do not model costs, slippage, executable fills, portfolio weights, turnover constraints or capital limits. They must not be described as backtest performance or validated strategy results.
