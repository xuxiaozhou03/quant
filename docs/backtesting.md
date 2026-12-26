# Backtesting Framework Specification

## 1. Scope

Stage 5 builds a reproducible daily, event-driven ETF portfolio simulator. It is a research backtest only: no broker connection, live orders, or claim of guaranteed fills.

Inputs:
- Current filtered ETF list and ETF adjusted OHLCV files in data/klines/.
- Date-T ETF features and ranks in data/features/etf/.
- Versioned strategy and cost assumptions in config/backtest.json.

Initial strategy:
- Monthly rebalance.
- At each month-end signal date T, rank the valid tracked ETFs by date-T return_20d_rank (lower rank is stronger).
- Target the top 10 ETFs, equal-weighted.
- Signal is available after close T; execution is at the next global ETF trading date's open.
- If a target has no valid open on execution date, skip it and consider the next-ranked ETF with a valid open. Existing holdings without an execution open are frozen until a later tradable date.

## 2. Event ordering and no-lookahead rules

For each global trading date:
1. Read only signal features dated on or before the previous close.
2. At the open, execute any rebalance scheduled from the prior signal date.
3. Process sells before buys.
4. Mark holdings at the current close; if a held ETF has no close observation, carry its last available close and flag the position as stale.
5. Calculate cash, positions, equity, daily return, benchmark and costs.

A month-end signal uses the last available global market date in that calendar month. Its execution date is the next available global market date. The signal cannot use that execution date's close, volume, high, low, or other future information. Open availability is used only to decide whether an order can be attempted at the open; full-day volume is not used to infer fill capacity.

## 3. Portfolio accounting

- Initial capital: CNY 1,000,000 (configurable).
- Holdings are tracked in ETF units; cash is tracked separately.
- Target weights are equal among the selected and tradable target ETFs; target quantities are rounded down to the configured 100-unit ETF lot, leaving residual cash.
- On a rebalance, frozen untradable holdings remain in the portfolio; the remaining equity is allocated equally across tradable targets.
- Sells are executed before buys. Buys are scaled down if available cash is insufficient.
- Equity is cash plus marked position value.
- Daily NAV is equity divided by initial capital.
- Turnover is traded reference notional divided by prior close equity; report both daily and cumulative values.
- All accounting calculations use full precision; output rounding is for display only.

## 4. Transaction costs and execution assumptions

The initial illustrative assumptions are stored in config/backtest.json:
- Commission rate per side: 0.03% of fill notional.
- Slippage rate per side: 0.05% against the portfolio (buy fill = open × (1 + slippage), sell fill = open × (1 - slippage)).
- No minimum commission is assumed because broker/account terms are unknown.
- Other taxes/fees are set to zero in v1 and must remain visible in the configuration.

These are explicit research assumptions, not a statement of the user's actual brokerage fees. Sensitivity tests belong to stage 6.

## 5. Tradability and missing data

- A trade requires a valid positive open on the execution date.
- Do not use same-day volume, high, low, or close to decide whether an order was tradable at the open.
- If an existing position has no open, it cannot be changed on that date and is frozen.
- If a held ETF has no close observation, mark it at its last available close and flag the valuation as stale.
- The current data does not provide reliable historical limit-up/limit-down flags, order-book depth, bid/ask spread, or queue position. These are not simulated; the backtest must disclose this.
- A valid open is not proof that the full target quantity could have been filled. No market-impact model is included in v1.

## 6. Benchmark

The descriptive benchmark is the equal-weight average daily close-to-close return of all tracked ETFs with valid observations on that date, compounded into a benchmark NAV. It has no transaction costs and is not an executable portfolio. Compare strategy and benchmark over identical dates.

The benchmark and strategy use the current tracked ETF universe; historical membership is not point-in-time and contains survivorship/membership bias.

## 7. Output contract

Each backtest run writes:
- summary.json: configuration/version, dates, total and annualized return, annualized volatility, Sharpe (risk-free rate 0), maximum drawdown, benchmark return, excess return, turnover, trades and cost totals.
- daily.json: date, equity, NAV, daily return, benchmark return/NAV, cash, holdings count, stale holdings count, turnover, commissions and slippage.
- trades.json: execution date, signal date, ETF code, side, quantity, reference open, fill price, notional, commission, slippage cost and reason.
- holdings.json: daily ETF units, mark price, market value, portfolio weight and stale-price flag; daily output also records gross exposure, cash weight, drawdown, HHI and top-1/top-3 concentration.
- config.json: exact strategy and cost configuration used.

Every output records strategy ID, data/feature version where available, config version, universe description and known limitations. A run must be reproducible from the same input data and configuration.

## 8. Metrics

- Total return = final NAV - 1.
- Annualized return = (final NAV / initial NAV)^(252 / valid daily return count) - 1.
- Annualized volatility = sample standard deviation of daily returns × sqrt(252).
- Sharpe = mean daily return / sample standard deviation × sqrt(252), with risk-free rate 0.
- Maximum drawdown is the minimum of NAV / running peak - 1.
- Excess return is strategy total return minus benchmark total return over identical dates.
- Turnover and costs must be reported; gross and net returns must not be conflated.

## 9. Initial baseline and limits

The first run is a transparent monthly top-10 momentum baseline. It is not selected because stage 4 established predictive power; stage 4 results were exploratory and inconclusive. The backtest is a mechanical execution/accounting test and baseline, not strategy validation.

No survivorship-free historical universe, market-impact model, limit-order simulation, intraday data, or broker-specific fee schedule is available. Stage 6 must test cost sensitivity, parameter stability, subperiods and out-of-sample behavior before any strategy conclusion.
