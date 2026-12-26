#!/usr/bin/env python3
"""Event-driven monthly ETF momentum baseline backtest."""
from __future__ import annotations

import json
import math
from bisect import bisect_right
import statistics
import sys
from pathlib import Path
from typing import Any

DATA = Path("data")
CONFIG_PATH = Path("config/backtest.json")


def read_compact(path: Path) -> tuple[list[str], list[dict[str, Any]]]:
    obj = json.loads(path.read_text(encoding="utf-8"))
    fields, values = obj.get("fields"), obj.get("data")
    if not isinstance(fields, list) or not isinstance(values, list):
        raise ValueError(f"{path}: invalid compact dataset")
    rows = []
    for i, row in enumerate(values):
        if not isinstance(row, list) or len(row) != len(fields):
            raise ValueError(f"{path}: row {i} width mismatch")
        rows.append(dict(zip(fields, row)))
    return fields, rows


def finite(value: Any) -> float | None:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    number = float(value)
    return number if math.isfinite(number) else None


def safe_price(row: dict[str, Any] | None, field: str) -> float | None:
    if row is None:
        return None
    value = finite(row.get(field))
    return value if value is not None and value > 0 else None


def month_end_dates(dates: list[str]) -> list[str]:
    by_month: dict[str, str] = {}
    for day in dates:
        by_month[day[:7]] = day
    return [by_month[key] for key in sorted(by_month)]


def build_signal_schedule(
    etfs: list[dict[str, Any]],
    features_by_code: dict[str, dict[str, dict[str, Any]]],
    market_dates: list[str],
    holdings_count: int,
    signal_field: str = "return_20d_rank",
    lower_rank_is_stronger: bool = True,
    feature_dates_by_code: dict[str, list[str]] | None = None,
    minimum_history_observations: int = 0,
) -> tuple[dict[str, tuple[str, list[str]]], str]:
    positions = {day: i for i, day in enumerate(market_dates)}
    schedule: dict[str, tuple[str, list[str]]] = {}
    first_signal_date = None
    for signal_date in month_end_dates(market_dates):
        candidates = []
        for etf in etfs:
            code = str(etf["code"])
            if minimum_history_observations > 0:
                history_dates = (feature_dates_by_code or {}).get(code, [])
                if bisect_right(history_dates, signal_date) < minimum_history_observations:
                    continue
            row = features_by_code.get(code, {}).get(signal_date)
            rank = finite(row.get(signal_field)) if row else None
            if rank is not None:
                candidates.append((rank, code))
        candidates.sort(key=lambda item: (item[0] if lower_rank_is_stronger else -item[0], item[1]))
        if len(candidates) < holdings_count:
            continue
        signal_index = positions[signal_date]
        if signal_index + 1 >= len(market_dates):
            continue
        execution_date = market_dates[signal_index + 1]
        schedule[execution_date] = (signal_date, [code for _, code in candidates])
        if first_signal_date is None:
            first_signal_date = signal_date
    if first_signal_date is None:
        raise ValueError("no month-end date has enough valid ETF momentum ranks")
    return schedule, first_signal_date


def compute_target_weights(
    codes: list[str],
    features_by_code: dict[str, dict[str, dict[str, Any]]],
    signal_date: str,
    weighting: str = "equal",
    risk_measure: str | None = None,
    max_position_weight: float = 1.0,
    returns_by_code: dict[str, dict[str, float]] | None = None,
    lookback: int = 60,
) -> dict[str, float]:
    if not codes:
        return {}
    if max_position_weight <= 0:
        raise ValueError("max_position_weight must be positive")
    raw: dict[str, float] = {}
    for code in codes:
        if weighting == "equal":
            raw[code] = 1.0
            continue
        if weighting == "risk_parity":
            raw[code] = 1.0
            continue
        if weighting not in {"inverse_volatility", "inverse_downside_volatility"}:
            raise ValueError(f"unsupported portfolio weighting: {weighting}")
        feature = features_by_code.get(code, {}).get(signal_date)
        value = finite(feature.get(risk_measure)) if feature and risk_measure else None
        if value is not None and value > 0:
            raw[code] = 1.0 / value
    if not raw:
        return {}
    if weighting == "risk_parity":
        # Risk parity uses common historical observations; fall back to equal weights if history is insufficient.
        matrix = common_return_matrix(codes, returns_by_code or {}, signal_date, lookback)
        raw = {code: weight for code, weight in zip(codes, risk_parity_weights(covariance_matrix(matrix))) } if matrix is not None else {code: 1.0 for code in codes}
    cap = min(1.0, float(max_position_weight))
    if len(raw) * cap < 1.0:
        return {code: cap for code in raw}

    weights: dict[str, float] = {}
    active = list(raw)
    remaining = 1.0
    while active and remaining > 1e-12:
        total = sum(raw[code] for code in active)
        proposals = {code: remaining * raw[code] / total for code in active}
        capped = [code for code, weight in proposals.items() if weight > cap + 1e-12]
        if not capped:
            weights.update(proposals)
            break
        for code in capped:
            weights[code] = cap
            remaining -= cap
        active = [code for code in active if code not in set(capped)]
    return weights


def limit_trade_quantity(
    quantity: float,
    reference_price: float,
    lot_size: int,
    remaining_budget: float | None,
) -> tuple[float, float | None]:
    if remaining_budget is None:
        return quantity, None
    affordable = math.floor((max(0.0, remaining_budget) / reference_price) / lot_size) * lot_size
    executed = min(quantity, float(affordable))
    return executed, max(0.0, remaining_budget - executed * reference_price)


def select_gross_exposure(prior_equity: float, peak_equity: float, risk_controls: dict[str, Any]) -> float:
    maximum = min(1.0, max(0.0, float(risk_controls.get("max_gross_exposure", 1.0))))
    if not risk_controls.get("enabled", False) or peak_equity <= 0:
        return maximum
    drawdown = max(0.0, 1 - prior_equity / peak_equity)
    exposure = maximum
    for rule in sorted(risk_controls.get("drawdown_rules", []), key=lambda item: float(item["drawdown_threshold"])):
        if drawdown >= float(rule["drawdown_threshold"]):
            exposure = min(exposure, float(rule["max_gross_exposure"]))
    return max(0.0, min(maximum, exposure))


def common_return_matrix(
    codes: list[str],
    returns_by_code: dict[str, dict[str, float]],
    signal_date: str,
    lookback: int = 60,
) -> list[list[float]] | None:
    if not codes:
        return None
    common_dates = None
    for code in codes:
        available = {day for day in returns_by_code.get(code, {}) if day <= signal_date}
        common_dates = available if common_dates is None else common_dates.intersection(available)
        if not common_dates:
            return None
    selected_dates = sorted(common_dates)[-lookback:]
    if len(selected_dates) < 30:
        return None
    return [[returns_by_code[code][day] for code in codes] for day in selected_dates]


def covariance_matrix(matrix: list[list[float]]) -> list[list[float]]:
    if len(matrix) < 2 or not matrix[0]:
        raise ValueError("covariance requires at least two observations")
    columns = list(zip(*matrix))
    means = [statistics.fmean(column) for column in columns]
    size = len(columns)
    result = [[0.0 for _ in range(size)] for _ in range(size)]
    for i in range(size):
        for j in range(size):
            result[i][j] = sum(
                (matrix[row][i] - means[i]) * (matrix[row][j] - means[j])
                for row in range(len(matrix))
            ) / (len(matrix) - 1)
    return result


def risk_parity_weights(covariance: list[list[float]]) -> list[float]:
    size = len(covariance)
    weights = [1.0 / size] * size
    for _ in range(2000):
        marginal = [
            sum(covariance[i][j] * weights[j] for j in range(size))
            for i in range(size)
        ]
        if any(value <= 1e-14 or not math.isfinite(value) for value in marginal):
            return [1.0 / size] * size
        proposed = [1.0 / value for value in marginal]
        total = sum(proposed)
        proposed = [value / total for value in proposed]
        updated = [0.5 * old + 0.5 * new for old, new in zip(weights, proposed)]
        updated_total = sum(updated)
        updated = [value / updated_total for value in updated]
        if max(abs(a - b) for a, b in zip(updated, weights)) < 1e-10:
            weights = updated
            break
        weights = updated
    return weights


def estimate_portfolio_volatility(
    codes: list[str],
    weights: dict[str, float],
    returns_by_code: dict[str, dict[str, float]],
    signal_date: str,
    lookback: int,
    annualization_days: int,
) -> float | None:
    matrix = common_return_matrix(codes, returns_by_code, signal_date, lookback)
    if matrix is None:
        return None
    portfolio_returns = [
        sum(weights[code] * row[index] for index, code in enumerate(codes))
        for row in matrix
    ]
    daily_std = sample_std(portfolio_returns)
    return daily_std * math.sqrt(annualization_days) if daily_std is not None else None


def sample_std(values: list[float]) -> float | None:
    if len(values) < 2:
        return None
    return statistics.stdev(values)


def compact_payload(dataset: str, fields: list[str], rows: list[list[Any]], **metadata: Any) -> dict[str, Any]:
    return {"schema_version": 1, "dataset": dataset, **metadata, "fields": fields, "data": rows}


def write_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(payload, ensure_ascii=False, separators=(",", ":"), allow_nan=False) + "\n", encoding="utf-8")
    tmp.replace(path)


def run_backtest(
    config_override: dict[str, Any] | None = None,
    write_detail: bool = True,
    start_signal_date_override: str | None = None,
) -> dict[str, Any]:
    config = config_override if config_override is not None else json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
    strategy = config["strategy"]
    portfolio_config = config["portfolio"]
    costs = config["costs"]
    execution = config["execution"]
    holdings_count = int(strategy["holdings_count"])
    lot_size = int(execution["lot_size"])
    initial_capital = float(portfolio_config["initial_capital"])
    commission_rate = float(costs["commission_rate_per_side"])
    slippage_rate = float(costs["slippage_rate_per_side"])
    annualization_days = int(portfolio_config["annualization_days"])
    weighting = str(strategy.get("weighting", "equal"))
    risk_measure = strategy.get("risk_measure")
    max_position_weight = float(strategy.get("max_position_weight", 1.0))
    risk_controls = config.get("risk_controls", {})

    _, etfs = read_compact(DATA / "etf" / "list.json")
    features_by_code: dict[str, dict[str, dict[str, Any]]] = {}
    feature_dates_by_code: dict[str, list[str]] = {}
    klines_by_code: dict[str, dict[str, dict[str, Any]]] = {}
    market_date_set: set[str] = set()
    for etf in etfs:
        code = str(etf["code"])
        feature_path = DATA / "features" / "etf" / f"{code}.json"
        kline_path = DATA / "klines" / f"{code}.json"
        if not feature_path.is_file() or not kline_path.is_file():
            continue
        _, feature_rows = read_compact(feature_path)
        _, kline_rows = read_compact(kline_path)
        features_by_code[code] = {row["date"]: row for row in feature_rows}
        feature_dates_by_code[code] = sorted(features_by_code[code])
        klines_by_code[code] = {row["date"]: row for row in kline_rows}
        market_date_set.update(klines_by_code[code])
    returns_by_code: dict[str, dict[str, float]] = {}
    for code, rows in klines_by_code.items():
        previous_close = None
        series: dict[str, float] = {}
        for day in sorted(rows):
            close = safe_price(rows[day], "close")
            if close is not None:
                if previous_close is not None:
                    series[day] = close / previous_close - 1
                previous_close = close
        returns_by_code[code] = series
    market_dates = sorted(market_date_set)
    if len(market_dates) < 2:
        raise ValueError("not enough ETF market dates")

    schedule, start_signal_date = build_signal_schedule(
        etfs, features_by_code, market_dates, holdings_count,
        signal_field=strategy["signal_field"],
        lower_rank_is_stronger=bool(strategy["lower_rank_is_stronger"]),
        feature_dates_by_code=feature_dates_by_code,
        minimum_history_observations=int(config.get("universe", {}).get("minimum_history_observations", 0)),
    )
    if start_signal_date_override is not None:
        if start_signal_date_override not in market_dates:
            raise ValueError(f"common start date is not a market date: {start_signal_date_override}")
        start_signal_date = start_signal_date_override
    start_index = market_dates.index(start_signal_date)
    dates = market_dates[start_index:]

    # Initial benchmark reference closes are the latest available closes at the first signal date.
    benchmark_previous_close: dict[str, float] = {}
    for code, rows in klines_by_code.items():
        available = [day for day in rows if day <= start_signal_date]
        if not available:
            continue
        close = safe_price(rows[max(available)], "close")
        if close is not None:
            benchmark_previous_close[code] = close

    cash = initial_capital
    positions: dict[str, float] = {}
    last_close: dict[str, float] = {}
    previous_equity = initial_capital
    peak_equity = initial_capital
    gross_exposure_target = select_gross_exposure(initial_capital, initial_capital, risk_controls)
    benchmark_nav = 1.0
    daily_rows: list[dict[str, Any]] = []
    trades: list[dict[str, Any]] = []
    holdings_rows: list[dict[str, Any]] = []
    total_commission = 0.0
    total_slippage_cost = 0.0
    total_turnover = 0.0
    stale_valuation_days = 0

    for date_index, day in enumerate(dates):
        prior_equity = previous_equity
        daily_reference_notional = 0.0
        daily_commission = 0.0
        daily_slippage = 0.0
        schedule_item = schedule.get(day)
        if schedule_item is not None:
            signal_date, ranked_candidates = schedule_item
            current_rows = {
                code: rows.get(day)
                for code, rows in klines_by_code.items()
            }
            tradable_targets = []
            for code in ranked_candidates:
                if safe_price(current_rows.get(code), "open") is None:
                    continue
                if weighting in {"inverse_volatility", "inverse_downside_volatility"}:
                    feature = features_by_code.get(code, {}).get(signal_date)
                    risk_value = finite(feature.get(risk_measure)) if feature and risk_measure else None
                    if risk_value is None or risk_value <= 0:
                        continue
                tradable_targets.append(code)
                if len(tradable_targets) >= holdings_count:
                    break

            if tradable_targets:
                equity_open = cash
                frozen_value = 0.0
                open_prices: dict[str, float | None] = {}
                for code, units in positions.items():
                    open_price = safe_price(current_rows.get(code), "open")
                    open_prices[code] = open_price
                    mark = open_price if open_price is not None else last_close.get(code, 0.0)
                    equity_open += units * mark
                    if open_price is None:
                        frozen_value += units * mark
                free_equity = max(0.0, equity_open - frozen_value)
                target_weights = compute_target_weights(
                    tradable_targets, features_by_code, signal_date,
                    weighting=weighting,
                    risk_measure=str(risk_measure) if risk_measure else None,
                    max_position_weight=max_position_weight,
                    returns_by_code=returns_by_code,
                    lookback=int(strategy.get("risk_lookback_observations", 60)),
                )
                tradable_targets = [code for code in tradable_targets if code in target_weights]
                gross_exposure_target = select_gross_exposure(prior_equity, peak_equity, risk_controls)
                volatility_target = finite(strategy.get("volatility_target_annualized"))
                if volatility_target is not None:
                    estimated_volatility = estimate_portfolio_volatility(
                        tradable_targets, target_weights, returns_by_code, signal_date,
                        int(strategy.get("risk_lookback_observations", 60)), annualization_days,
                    )
                    volatility_exposure = min(1.0, volatility_target / estimated_volatility) if estimated_volatility and estimated_volatility > 0 else 0.0
                    gross_exposure_target = min(gross_exposure_target, volatility_exposure)
                target_units: dict[str, float] = {}
                for code in tradable_targets:
                    open_price = safe_price(current_rows.get(code), "open")
                    if open_price is None:
                        continue
                    target_value = free_equity * gross_exposure_target * target_weights[code]
                    units = math.floor((target_value / open_price) / lot_size) * lot_size
                    if units >= lot_size:
                        target_units[code] = float(units)

                # Sell reductions and non-target tradable positions first.
                turnover_cap = finite(strategy.get("max_turnover_per_rebalance"))
                remaining_turnover_budget = prior_equity * turnover_cap if turnover_cap is not None else None
                for code in list(positions):
                    open_price = open_prices.get(code)
                    if open_price is None:
                        continue
                    current_units = positions.get(code, 0.0)
                    desired_units = target_units.get(code, 0.0)
                    quantity = max(0.0, current_units - desired_units)
                    quantity = math.floor(quantity / lot_size) * lot_size
                    quantity, remaining_turnover_budget = limit_trade_quantity(
                        quantity, open_price, lot_size, remaining_turnover_budget,
                    )
                    if quantity < lot_size:
                        continue
                    fill_price = open_price * (1 - slippage_rate)
                    notional = quantity * fill_price
                    commission = notional * commission_rate
                    slippage_cost = quantity * (open_price - fill_price)
                    cash += notional - commission
                    positions[code] = current_units - quantity
                    if positions[code] < lot_size:
                        positions.pop(code, None)
                    daily_reference_notional += quantity * open_price
                    daily_commission += commission
                    daily_slippage += slippage_cost
                    trades.append({
                        "signal_date": signal_date, "date": day, "code": code, "side": "sell",
                        "quantity": quantity, "reference_open": open_price, "fill_price": fill_price,
                        "reference_notional": quantity * open_price, "fill_notional": notional,
                        "commission": commission, "slippage_cost": slippage_cost,
                        "reason": "monthly_rebalance",
                    })

                # Buy increases and new targets using remaining cash.
                for code in tradable_targets:
                    desired_units = target_units.get(code, 0.0)
                    current_units = positions.get(code, 0.0)
                    quantity_needed = max(0.0, desired_units - current_units)
                    quantity_needed = math.floor(quantity_needed / lot_size) * lot_size
                    open_price = safe_price(current_rows.get(code), "open")
                    if quantity_needed < lot_size or open_price is None:
                        continue
                    fill_price = open_price * (1 + slippage_rate)
                    cost_per_unit = fill_price * (1 + commission_rate)
                    affordable = math.floor((cash / cost_per_unit) / lot_size) * lot_size if cost_per_unit > 0 else 0
                    quantity = min(quantity_needed, affordable)
                    quantity, remaining_turnover_budget = limit_trade_quantity(
                        quantity, open_price, lot_size, remaining_turnover_budget,
                    )
                    if quantity < lot_size:
                        continue
                    notional = quantity * fill_price
                    commission = notional * commission_rate
                    slippage_cost = quantity * (fill_price - open_price)
                    cash -= notional + commission
                    positions[code] = positions.get(code, 0.0) + quantity
                    daily_reference_notional += quantity * open_price
                    daily_commission += commission
                    daily_slippage += slippage_cost
                    trades.append({
                        "signal_date": signal_date, "date": day, "code": code, "side": "buy",
                        "quantity": quantity, "reference_open": open_price, "fill_price": fill_price,
                        "reference_notional": quantity * open_price, "fill_notional": notional,
                        "commission": commission, "slippage_cost": slippage_cost,
                        "reason": "monthly_rebalance",
                    })

        # Mark the portfolio at close. Missing closes use the last known close and are flagged.
        stale_count = 0
        stale_codes: set[str] = set()
        for code in list(positions):
            row = klines_by_code.get(code, {}).get(day)
            close = safe_price(row, "close")
            if close is not None:
                last_close[code] = close
            else:
                stale_count += 1
                stale_codes.add(code)
                if code not in last_close:
                    open_price = safe_price(row, "open")
                    if open_price is not None:
                        last_close[code] = open_price
        equity = cash + sum(units * last_close.get(code, 0.0) for code, units in positions.items())
        if equity <= 0 or not math.isfinite(equity):
            raise ValueError(f"portfolio equity invalid on {day}: {equity}")
        daily_return = equity / prior_equity - 1 if prior_equity > 0 else 0.0
        nav = equity / initial_capital
        gross_market_value = sum(units * last_close.get(code, 0.0) for code, units in positions.items())
        gross_exposure = gross_market_value / equity
        cash_weight = cash / equity
        peak_equity = max(peak_equity, equity)
        drawdown = equity / peak_equity - 1
        position_weights = sorted(
            [units * last_close.get(code, 0.0) / equity for code, units in positions.items()],
            reverse=True,
        )
        hhi = sum(weight * weight for weight in position_weights)
        top1_weight = position_weights[0] if position_weights else 0.0
        top3_weight = sum(position_weights[:3])
        for code, units in positions.items():
            mark_price = last_close.get(code, 0.0)
            market_value = units * mark_price
            holdings_rows.append({
                "date": day, "code": code, "units": units, "mark_price": mark_price,
                "market_value": market_value, "weight": market_value / equity,
                "stale": 1 if code in stale_codes else 0,
            })
        previous_equity = equity
        stale_valuation_days += stale_count

        # Equal-weight tracked-universe benchmark, using each ETF's next observed close.
        benchmark_returns = []
        for code, rows in klines_by_code.items():
            row = rows.get(day)
            close = safe_price(row, "close")
            if close is None:
                continue
            previous_close = benchmark_previous_close.get(code)
            if date_index > 0 and previous_close is not None and previous_close > 0:
                benchmark_returns.append(close / previous_close - 1)
            benchmark_previous_close[code] = close
        benchmark_daily_return = statistics.fmean(benchmark_returns) if benchmark_returns else 0.0
        if date_index > 0:
            benchmark_nav *= 1 + benchmark_daily_return

        turnover = daily_reference_notional / prior_equity if prior_equity > 0 else 0.0
        total_turnover += turnover
        total_commission += daily_commission
        total_slippage_cost += daily_slippage
        daily_rows.append({
            "date": day,
            "equity": equity,
            "nav": nav,
            "daily_return": daily_return,
            "benchmark_daily_return": benchmark_daily_return if date_index > 0 else 0.0,
            "benchmark_nav": benchmark_nav,
            "cash": cash,
            "holding_count": len(positions),
            "stale_holding_count": stale_count,
            "drawdown": drawdown,
            "gross_exposure": gross_exposure,
            "target_gross_exposure": gross_exposure_target,
            "cash_weight": cash_weight,
            "hhi": hhi,
            "top1_weight": top1_weight,
            "top3_weight": top3_weight,
            "turnover": turnover,
            "traded_reference_notional": daily_reference_notional,
            "commission": daily_commission,
            "slippage_cost": daily_slippage,
        })

    returns = [row["daily_return"] for row in daily_rows[1:]]
    benchmark_total_return = benchmark_nav - 1
    final_nav = daily_rows[-1]["nav"]
    total_return = final_nav - 1
    n_periods = len(returns)
    annualized_return = (final_nav ** (annualization_days / n_periods) - 1) if n_periods > 0 and final_nav > 0 else None
    daily_std = sample_std(returns)
    annualized_volatility = daily_std * math.sqrt(annualization_days) if daily_std is not None else None
    sharpe = statistics.fmean(returns) / daily_std * math.sqrt(annualization_days) if daily_std and daily_std > 0 else None
    peak = 1.0
    max_drawdown = 0.0
    for row in daily_rows:
        peak = max(peak, row["nav"])
        max_drawdown = min(max_drawdown, row["nav"] / peak - 1)
    summary = {
        "run_id": strategy["id"],
        "strategy_name": strategy["name"],
        "start_date": daily_rows[0]["date"],
        "end_date": daily_rows[-1]["date"],
        "trading_days": len(daily_rows),
        "total_return": total_return,
        "annualized_return": annualized_return,
        "annualized_volatility": annualized_volatility,
        "sharpe": sharpe,
        "max_drawdown": max_drawdown,
        "benchmark_total_return": benchmark_total_return,
        "excess_total_return": total_return - benchmark_total_return,
        "total_turnover": total_turnover,
        "total_trades": len(trades),
        "total_commission": total_commission,
        "total_slippage_cost": total_slippage_cost,
        "total_cost": total_commission + total_slippage_cost,
        "final_equity": daily_rows[-1]["equity"],
        "average_holding_count": statistics.fmean(row["holding_count"] for row in daily_rows),
        "average_gross_exposure": statistics.fmean(row["gross_exposure"] for row in daily_rows),
        "max_gross_exposure": max(row["gross_exposure"] for row in daily_rows),
        "average_cash_weight": statistics.fmean(row["cash_weight"] for row in daily_rows),
        "average_hhi": statistics.fmean(row["hhi"] for row in daily_rows),
        "average_top1_weight": statistics.fmean(row["top1_weight"] for row in daily_rows),
        "average_top3_weight": statistics.fmean(row["top3_weight"] for row in daily_rows),
        "max_position_weight_observed": max(row["top1_weight"] for row in daily_rows),
        "stale_valuation_days": stale_valuation_days,
    }

    run_id = strategy["id"]
    out_dir = DATA / "backtests" / run_id
    daily_fields = [
        "date", "equity", "nav", "daily_return", "benchmark_daily_return", "benchmark_nav",
        "cash", "holding_count", "stale_holding_count", "drawdown", "gross_exposure",
        "target_gross_exposure", "cash_weight", "hhi", "top1_weight", "top3_weight",
        "turnover", "traded_reference_notional", "commission", "slippage_cost",
    ]
    trade_fields = [
        "signal_date", "date", "code", "side", "quantity", "reference_open", "fill_price",
        "reference_notional", "fill_notional", "commission", "slippage_cost", "reason",
    ]
    holdings_fields = ["date", "code", "units", "mark_price", "market_value", "weight", "stale"]
    universe = {
        "etf_count": len(etfs),
        "membership_mode": "current_filtered_universe_not_point_in_time",
        "minimum_history_observations": int(config.get("universe", {}).get("minimum_history_observations", 0)),
    }
    if write_detail:
        out_dir.mkdir(parents=True, exist_ok=True)
        write_json(out_dir / "summary.json", compact_payload(
            "backtest_summary", list(summary.keys()), [list(summary.values())],
            run_id=run_id, config=config, universe=universe,
        ))
        write_json(out_dir / "daily.json", compact_payload(
            "backtest_daily", daily_fields,
            [[row.get(field) for field in daily_fields] for row in daily_rows],
            run_id=run_id, universe=universe,
        ))
        write_json(out_dir / "trades.json", compact_payload(
            "backtest_trades", trade_fields,
            [[trade.get(field) for field in trade_fields] for trade in trades],
            run_id=run_id, universe=universe,
        ))
        write_json(out_dir / "holdings.json", compact_payload(
            "backtest_holdings", holdings_fields,
            [[holding.get(field) for field in holdings_fields] for holding in holdings_rows],
            run_id=run_id, universe=universe,
        ))
        write_json(out_dir / "config.json", config)
    return summary


if __name__ == "__main__":
    try:
        print(json.dumps({"status": "success", **run_backtest()}, ensure_ascii=False))
    except Exception as exc:
        print(f"Backtest failed: {exc}", file=sys.stderr)
        raise SystemExit(1)
