# Portfolio Construction and Risk-Control Research

## 1. Research boundary

Stage 7 evaluates portfolio construction mechanics using the stage-5 monthly Top10 momentum baseline as a controlled signal-selection input. Stage 6 found that this signal baseline is not a validated strategy. Portfolio overlays are therefore risk/weighting experiments, not attempts to relabel the baseline as investable.

All scenarios use the same signal dates, next-global-trading-date open execution, initial capital, ETF lot size, commission and slippage assumptions. No leverage is permitted.

## 2. Weighting scenarios

1. Equal weight: equal target weight across the selected and tradable Top10.
2. Inverse volatility: target weights proportional to 1 / date-T 20-day realized volatility.
3. Inverse downside volatility: target weights proportional to 1 / date-T 20-day downside volatility.
4. Covariance-based equal risk contribution (risk parity) using the trailing 60 common ETF return observations; if fewer than 30 common observations exist, the implementation falls back to equal weights.
5. Equal weight with a 15% annualized portfolio-volatility target. Estimated volatility uses the trailing 60 common return observations; exposure is scaled down to min(100%, target volatility / estimated volatility), with no leverage. If the estimate is unavailable, exposure is held in cash.
6. Equal weight plus drawdown guard.
7. Inverse volatility plus drawdown guard.\n8. Cost stress (low/base/high) for inverse-volatility and volatility-target overlays.\n9. A 50% of prior equity per-rebalance turnover cap applied to the volatility-target overlay.

Inverse-volatility weighting is a single-asset risk proxy. The separate risk-parity scenario uses a covariance matrix and an iterative equal-risk-contribution solver. The volatility-target scenario scales gross exposure based on the estimated covariance-aware portfolio volatility.

## 3. Constraints

- Holdings target: 10 ETFs.
- Maximum single ETF target weight: 20%.
- Maximum gross exposure: 100%; no leverage.
- Residual allocation remains in cash.
- ETF quantities are rounded down to 100-unit lots.
- If a required risk feature is missing or non-positive, skip that candidate and continue down the date-T momentum ranking.
- Existing positions without a valid execution open remain frozen.
- Transaction costs use the same configuration as the baseline.

## 4. Drawdown guard

The drawdown guard is checked at each monthly rebalance using the portfolio's prior-close drawdown from its running peak:
- Drawdown at least 20%: cap target gross exposure at 50%.
- Drawdown at least 30%: cap target gross exposure at 25%.

The guard acts only at the next scheduled monthly rebalance; it does not force intramonth liquidation. When both a volatility target and drawdown guard are enabled, the lower exposure limit applies. This is a predeclared rule for sensitivity testing, not an optimized threshold.

## 5. Portfolio diagnostics

For each scenario, report:
- return, volatility, Sharpe and maximum drawdown;
- turnover, trades, commissions and slippage;
- average and maximum gross exposure and cash weight;
- average HHI (sum of squared position weights), average top-1 and top-3 concentration;
- average pairwise correlation of held ETFs over the trailing 60 ETF observations where sufficient data exists;
- market-state and calendar-year breakdowns.

Correlation and concentration are descriptive. Missing price history reduces the valid pair count; no forward filling is used for correlation.

## 6. Costs, turnover and time splits\n\nThe low/base/high cost profiles are respectively 0.01%/0.025%, 0.03%/0.05%, and 0.05%/0.10% commission/slippage per side. The turnover-cap experiment limits total reference notional traded at each monthly rebalance to 50% of prior-close equity; sells consume the budget before buys. Each portfolio scenario is also reported over the same in-sample, validation and temporal-holdout diagnostic splits defined in `config/portfolio.json`. The temporal holdout remains contaminated by prior full-history exploration.\n\n## 7. Acceptance boundary

A weighting/risk overlay is not accepted because it improves one full-sample metric. It must show:
- lower risk without an unreasonable return sacrifice;
- stability across time periods and costs;
- reasonable concentration and turnover;
- no dependence on a small number of ETF/date observations;
- improvement in a fresh, predeclared validation process.

The temporal holdout used in stage 6 is already contaminated by full-history exploratory work. Stage 7 results remain exploratory and cannot be described as independent out-of-sample confirmation.
