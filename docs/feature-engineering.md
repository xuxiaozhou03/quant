# Feature Engineering Specification

## 1. Purpose and storage model

The feature pipeline is independent from raw-data collection. It reads `data/etf/list.json`, `data/klines/`, and `data/valuation/`, and writes only `data/features/`.

Every feature record is keyed by trading date. Longitudinal features describe one ETF/index against its own past; cross-sectional features describe that ETF against the full tracked ETF universe on the same date. They are stored together in each ETF's daily record.

- ETF: `data/features/etf/{ETF_CODE}.json`
- Index: `data/features/index/{INDEX_CODE}.json`
- Definitions: `data/features/metadata/feature_definitions.json` (to be added with the implementation)

No separate rankings dataset is required. Technical indicators with user-selectable parameters (MA/EMA, MACD, RSI, KDJ, Bollinger Bands, ATR, etc.) remain on-demand calculations.

## 2. Data availability rules

Only calculate a feature when its required source fields exist and are valid. Missing inputs produce null; never infer premium rate, turnover rate, historical fund size, or other unavailable values.

Available raw inputs:
- ETF daily adjusted OHLC, volume, amount, change and change_pct.
- Index PE/PB/PS value and source-provided historical percentile.
- Current ETF metadata snapshot: scale, index mapping, and premium_rate_pct.

The current metadata snapshot is not a historical time series. Do not copy today's scale or premium rate into earlier dates. Do not generate historical scale/premium rankings.

## 3. ETF longitudinal features

All rolling windows use trading observations, not calendar days. A feature for date T may use T and earlier observations only.

### Returns and price position
- `return_{N}d`: close[T] / close[T-N] - 1; N in 1, 5, 10, 20, 60, 120, 250.
- `price_high_{N}d`, `price_low_{N}d`: rolling max(high) and min(low), N in 20, 60, 250.
- `price_position_{N}d`: (close - rolling_low) / (rolling_high - rolling_low), N in 20, 60, 250; null if range is zero.
- `distance_from_high_{N}d`: close / rolling_high - 1, N in 20, 60, 250.
- `distance_from_low_{N}d`: close / rolling_low - 1, N in 20, 60, 250.

### Risk
- `volatility_{N}d`: sample standard deviation of daily simple returns over N observations * sqrt(252), N in 20, 60, 120, 250.
- `downside_volatility_{N}d`: sample standard deviation of negative daily returns over N observations * sqrt(252), N in 20, 60.
- `max_drawdown_{N}d`: minimum drawdown from the running peak within the trailing N-observation window, N in 20, 60, 120, 250.
- `daily_amplitude`: (high - low) / previous close.
- `gap_pct`: open / previous close - 1.

### Liquidity and trading activity
- `amount_ma_{N}d` and `amount_median_{N}d`: rolling mean/median amount, N in 5, 20, 60.
- `volume_ma_{N}d`: rolling mean volume, N in 20, 60.
- `amount_ratio_20d_60d`: amount_ma_20d / amount_ma_60d; null if denominator is zero.
- `zero_volume_days_20d`: count of zero-volume observations in trailing 20 observations.

### Valuation (joined by ETF's index_code and exact date)
- `pe_value`, `pb_value`, `ps_value`: matching index valuation value.
- `pe_percentile`, `pb_percentile`, `ps_percentile`: source-provided historical percentile.
- `pe_change_20d`, `pb_change_20d`, `ps_change_20d`: current value / value 20 valuation observations earlier - 1.
- `pe_zscore`, `pb_zscore`, `ps_zscore`: expanding-history z-score, requiring at least 60 valid observations and using observations through current date only.

No valuation observation on a date means null; do not forward-fill across missing dates in the first version.

### ETF relative to its tracking index
Join ETF and index daily returns on exact dates; do not silently align to nearest dates.
- `excess_return_{N}d`: ETF cumulative return over N observations minus index cumulative return over the same dates, N in 1, 5, 20, 60, 120, 250.
- `tracking_error_{N}d`: sample standard deviation of daily ETF-minus-index returns * sqrt(252), N in 20, 60, 250.
- `correlation_{N}d`: Pearson correlation of daily ETF and index returns, N in 20, 60, 250.
- `beta_{N}d`: covariance(ETF returns, index returns) / variance(index returns), N in 60, 250.

If the matched observations are insufficient, or index variance is zero, return null.

## 4. ETF cross-sectional features: full tracked universe only

For each date and each metric, rank all eligible ETFs with a valid value for that metric. No category-specific ranking is generated.

Store the following rank fields in the same ETF daily record:
- Returns: `return_{N}d_rank`, N in 1, 5, 20, 60, 120, 250; descending (higher return is rank 1).
- Risk: `volatility_{N}d_rank`, N in 20, 60, 250; ascending (lower volatility is rank 1).
- Drawdown: `max_drawdown_{N}d_rank`, N in 20, 60, 250; descending (a drawdown closer to zero is better).
- Liquidity: `amount_ma_{N}d_rank`, N in 20, 60; descending.
- Valuation: `pe_percentile_rank`, `pb_percentile_rank`, `ps_percentile_rank`; ascending (lower own-history valuation percentile ranks first).
- Relative performance: `excess_return_{N}d_rank`, N in 20, 60, 250; descending.
- Tracking quality: `tracking_error_{N}d_rank`, N in 20, 60, 250; ascending.

Ranking rules:
- Rank independently for each date and each metric.
- Competition ranking: ties share a rank and the next rank is skipped (1, 2, 2, 4).
- Missing values do not participate and receive null rank.
- The ranking universe is the set of ETFs in the current tracked list that have a valid value on that date. Because historical ETF membership snapshots are not currently stored, historical rankings represent the current tracked universe, not a guaranteed point-in-time full market universe.
- Current `scale` and `premium_rate_pct` are snapshots only; do not backfill them or rank them historically.

## 5. Index longitudinal features

Calculate the same applicable returns, price position, volatility, and drawdown features from index daily K-lines only if index K-lines become available. The current repository stores ETF K-lines but not index K-lines, so do not fabricate index price features.

From existing PE/PB/PS series, store the index's daily valuation value, source historical percentile, and valid change/z-score features using the same valuation definitions above.

## 6. Missing data, warm-up and point-in-time safety

- Use null for unavailable or insufficiently warmed-up features.
- Rolling N-day features require N valid observations; return N-day features require N+1 closes.
- Use only information available on or before the feature date.
- No look-ahead, future-filled values, or fabricated data.
- Use full precision in calculations; round only when serializing for readability, consistently.
- Preserve raw source files unchanged.

## 7. Incremental and force execution

- Normal run recalculates affected histories safely, including enough lookback for rolling windows and any expanding valuation statistics. The initial implementation may rebuild all features if incremental correctness cannot be guaranteed.
- Force run rebuilds all ETF/index feature files and all historical cross-sectional ranks from source data.
- Build outputs in temporary files, validate all outputs, then atomically replace feature files. A failed build must not leave a half-written feature dataset.
- The feature workflow runs independently after a successful collection workflow, and can also be manually dispatched. It must not start collection itself.
