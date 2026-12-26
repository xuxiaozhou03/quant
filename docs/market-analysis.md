# Market Analysis Specification

## 1. Purpose and boundaries

The analysis layer converts the existing daily ETF feature files into date-aligned market statistics and ETF cross-sectional views. It does not create trading instructions or predict future returns.

Inputs:
- `data/etf/list.json`: current tracked ETF metadata snapshot.
- `data/features/etf/{ETF_CODE}.json`: date-keyed ETF features and same-date full tracked-universe ranks.
- `data/features/index/{INDEX_CODE}.json`: date-keyed tracking-index valuation features.
- `data/features/metadata/feature_definitions.json`: feature definitions and limitations.

Outputs:
- `data/analysis/market/daily.json`: one row per trading date, containing market breadth, return distribution, risk/liquidity distribution, and market-state dimensions.
- `data/analysis/etf/latest.json`: latest available cross-sectional ETF analysis panel. Historical longitudinal series remain in `data/features/etf/`; do not duplicate them.
- `data/analysis/metadata/analysis_definitions.json`: versioned definitions, thresholds, input coverage, and generation timestamp/date.

All outputs use the repository compact JSON convention: `fields` plus `data` arrays. Dates are ISO trading dates (`YYYY-MM-DD`) and rows are strictly ascending by date. Numeric values are finite numbers or null; never serialize NaN/Infinity.

## 2. Universe and alignment

- The analysis universe is the current filtered ETF list: scale strictly greater than 30 million, non-bond tracking index, and the largest ETF by scale for each index.
- It is a representative tracked universe, not all listed ETFs.
- Historical membership is not point-in-time. Each historical date is calculated from the ETF files currently present in the tracked list; survivorship/membership bias must be disclosed.
- Align records by exact trading date. Never forward-fill missing ETF features or index valuation observations.
- For each metric, the denominator is the number of ETFs with a valid value for that metric on that date. Always output the valid sample count.
- Missing values are excluded from counts, means, quantiles, breadth denominators, and ranks. A missing value is not treated as zero.
- ETF files with no row for a date do not participate in that date's cross-section.

## 3. Market breadth and return distribution

Calculate independently for horizons 1, 5, 20, and 60 trading days, where the feature exists:
- valid sample count;
- advancing count (`return > 0`), declining count (`return < 0`), unchanged count (`return == 0`);
- advancing/declining/unchanged ratios, each divided by the valid sample count;
- arithmetic mean, median, p10, p25, p75, p90, minimum, and maximum return.

A horizon with zero valid observations has null ratios and distribution statistics. Do not substitute 1-day breadth for longer-horizon breadth.

## 4. Risk and liquidity cross-section

For each date calculate the valid sample count, median, p75, and p90 for:
- annualized realized volatility: `volatility_20d`, `volatility_60d`;
- maximum drawdown: `max_drawdown_20d`, `max_drawdown_60d`;
- average daily traded amount: `amount_ma_20d`, `amount_ma_60d`.

Also calculate total tracked-universe `amount_ma_20d` across ETFs with valid values. This is the sum of each ETF's rolling average amount, not an exchange-wide official turnover statistic. Do not call it total market turnover.

## 5. Explainable market-state dimensions

Market state is descriptive, not a forecast or trade signal. The output must preserve component values and human-readable reasons.

Trend/breadth dimension (thresholds are sourced from versioned `config/market_analysis.json`):
- `strong`: median 20-day return is positive and 20-day advancing ratio is at least 0.55.
- `weak`: median 20-day return is negative and 20-day advancing ratio is at most 0.45.
- `mixed`: all other cases.
- `insufficient`: fewer than 30 valid 20-day return observations or either required statistic is unavailable.

Risk dimension:
- Use the daily cross-sectional median of valid `volatility_20d`.
- Compare it with the trailing 252 available market dates, including the current date, requiring at least 60 valid daily observations.
- Empirical percentile is the percentage of observations less than or equal to the current value (ties included).
- `high`: percentile >= 80; `low`: percentile <= 20; otherwise `normal`.
- If current median is missing or fewer than 60 valid historical observations exist, use `insufficient`.
- This is a percentile of the tracked ETF universe's daily median volatility, not an absolute volatility threshold.

Combined label:
- When both dimensions are available, combine as `strong|weak|mixed + high|normal|low risk`, e.g. `strong_high_risk`.
- If either dimension is insufficient, combined label is `insufficient`.
- Include trend and risk component values, thresholds/percentile, current cross-sectional sample counts, trailing-window valid market-date count, and reason text in the daily output. `risk_sample_count` is the current day's valid ETF volatility count; `risk_history_valid_count` is the number of valid daily market medians in the configured lookback.

The market-state label is recalculated independently for each trading date; there is no smoothing or hysteresis in v1. A label change is descriptive only. No hidden weights, opaque composite score, or inferred buy/sell recommendation is allowed.

## 6. ETF strength panel

The latest panel contains one row per tracked ETF with a valid latest feature row:
- identity: code, name, index_name, index_code, current scale snapshot;
- feature_date;
- returns and full-universe ranks for 1/5/20/60/120/250 trading days;\n- 5-observation change in 20-day return rank (previous rank minus current rank; positive means improving), 5-observation change in 20-day return, and count of top-quintile 20-day-rank observations among the latest 20 market dates;
- 20/60/250-day volatility, maximum drawdown and ranks;\n- 20/60-day downside volatility;
- 20-day average amount and rank;
- PE/PB/PS historical percentile and their ranks, where available.

Do not create an aggregate strength score. Users can sort/filter dimensions independently. Rank persistence uses the top 20% of valid ETF ranks on each date. Current scale is a snapshot only and must not be backfilled into historical rows.

## 7. Index valuation

Valuation observations are index-level data joined by ETF `index_code`, not ETF-specific valuation. Existing `data/features/index/` is the canonical time series. Any analysis view must retain `index_code` and clearly label PE/PB/PS as tracking-index valuation. Do not average unrelated indices into one market valuation number.

The source-of-truth thresholds and lookback parameters live in `config/market_analysis.json`. The generated `analysis_definitions.json` embeds the exact config used to build the outputs.\n\n## 8. Quality checks

- Strictly increasing, unique trading dates.
- No duplicate ETF code in latest panel.
- Counts are non-negative integers; breadth counts sum to valid count.
- Ratios are null when valid count is zero, otherwise within [0, 1].
- Quantiles are monotonic (p10 <= p25 <= median <= p75 <= p90).
- State labels must agree with the documented thresholds and must be insufficient when minimum sample requirements are not met.
- Every output number is finite; missing values are null.
- Rebuilding from identical inputs and configuration must produce byte-identical outputs apart from explicitly versioned generation metadata.
