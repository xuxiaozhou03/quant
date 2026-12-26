# Robustness and Out-of-Sample Validation Protocol

## 1. Purpose

Stage 6 tests whether the stage-5 baseline is sensitive to holdings count, transaction costs, time period and market state. It does not turn a weak baseline into a strategy by selecting the best-looking parameter combination.

## 2. Chronological periods

The fixed split in config/robustness.json is:
- In-sample: 2010-07-30 through 2018-12-31.
- Validation: 2019-01-01 through 2022-12-31.
- Temporal holdout diagnostic: 2023-01-01 through 2026-12-25.

The baseline parameters were specified before this split, but stage-4 exploratory research examined the full historical dataset. Therefore the final period is a temporal holdout diagnostic, not a pristine untouched out-of-sample confirmation. Do not use it to select parameters and then claim independent validation.

All period returns are compounded from daily portfolio returns within the same inclusive date range. The portfolio is continuous across period boundaries; no artificial liquidation or reset is inserted at split dates.

## 3. Parameter and cost sensitivity

Run the same monthly strategy with holdings counts 5, 10 and 20. For each, test:
- Low cost: commission 0.01%/side, slippage 0.025%/side.
- Base cost: commission 0.03%/side, slippage 0.05%/side.
- High cost: commission 0.05%/side, slippage 0.10%/side.

All other rules remain unchanged. Report all nine combinations, not only the best result. Do not select a winning combination using the temporal holdout diagnostic. In addition, run history-maturity sample filters requiring 252 and 756 ETF observations before an ETF can enter the signal cross-section; compare both with the unfiltered 0-observation baseline. This tests dependence on newer/shorter-history ETFs but does not remove current-universe survivorship bias.

## 4. Market-state segmentation

Group daily strategy returns by the date-level market state generated in stage 3. Report sample days, compounded return, annualized volatility, Sharpe and maximum drawdown where sample size is sufficient. State labels are descriptive and do not establish causality.

## 5. Rolling and subperiod stability

Report calendar-year returns and drawdowns for the fixed baseline. Also calculate overlapping 756-trading-observation rolling windows, stepping forward 63 observations each time. These windows test temporal stability without re-optimizing parameters; they are rolling performance diagnostics, not a re-optimized walk-forward strategy. A true walk-forward parameter-selection process is not claimed in v1 because the strategy is fixed and no training-time optimizer is used.

## 6. Acceptance and rejection

- Parameter stability requires neighboring holdings counts and cost profiles to show broadly consistent conclusions; a single best parameter is insufficient.
- Cost sensitivity must show how net performance changes as costs increase.
- Subperiod and market-state results must include valid-day counts; sparse periods/states are not used for firm conclusions.
- Out-of-sample results are reported once and are not fed back into parameter selection.
- A baseline that persistently underperforms the benchmark or has unacceptable drawdown remains rejected/deferred, even if one scenario looks favorable.

## 7. Known limitations

- The historical ETF universe is current membership, not point-in-time.
- The benchmark is a descriptive daily equal-weight return of ETFs with valid observations, not an executable portfolio.
- No market impact, bid/ask spread observations, limit-up/limit-down flags, queue position or broker-specific minimum commission is modeled.
- The temporal holdout is contaminated by earlier full-history exploratory analysis.
