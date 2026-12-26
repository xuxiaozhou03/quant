#!/usr/bin/env python3
"""Validate backtest accounting outputs and execution-cost invariants."""
from __future__ import annotations

import json
import math
import statistics
from pathlib import Path
from typing import Any

CONFIG_PATH = Path("config/backtest.json")


def read_dataset(path: Path, expected: str) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    obj = json.loads(path.read_text(encoding="utf-8"))
    if obj.get("schema_version") != 1 or obj.get("dataset") != expected:
        raise ValueError(f"{path}: invalid schema version or dataset")
    fields, data = obj.get("fields"), obj.get("data")
    if not isinstance(fields, list) or len(fields) != len(set(fields)) or not isinstance(data, list):
        raise ValueError(f"{path}: invalid fields/data")
    rows = []
    for i, values in enumerate(data):
        if not isinstance(values, list) or len(values) != len(fields):
            raise ValueError(f"{path}: row {i} width mismatch")
        row = dict(zip(fields, values))
        for key, value in row.items():
            if value is None or isinstance(value, str):
                continue
            if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(float(value)):
                raise ValueError(f"{path}: non-finite value in {key} row {i}")
        rows.append(row)
    return obj, rows


def validate(run_dir: Path, config_override: dict[str, Any] | None = None) -> dict[str, Any]:
    config = config_override if config_override is not None else json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
    strategy = config["strategy"]
    costs = config["costs"]
    lot_size = int(config["execution"]["lot_size"])
    if config["strategy"]["weighting"] not in {"equal", "inverse_volatility", "inverse_downside_volatility", "risk_parity"} or config["strategy"]["rebalance"] != "calendar_month_end" or not config["strategy"]["lower_rank_is_stronger"]:
        raise ValueError("unsupported strategy assumptions in configuration")
    if not 0 < float(config["strategy"].get("max_position_weight", 1.0)) <= 1:
        raise ValueError("invalid maximum position weight")
    turnover_cap = config["strategy"].get("max_turnover_per_rebalance")
    if turnover_cap is not None and not 0 < float(turnover_cap) <= 2:
        raise ValueError("invalid turnover cap")
    if config["strategy"]["weighting"] == "inverse_volatility" and config["strategy"].get("risk_measure") != "volatility_20d":
        raise ValueError("inverse-volatility weighting requires volatility_20d")
    if config["strategy"]["weighting"] == "inverse_downside_volatility" and config["strategy"].get("risk_measure") != "downside_volatility_20d":
        raise ValueError("inverse downside weighting requires downside_volatility_20d")
    volatility_target = config["strategy"].get("volatility_target_annualized")
    if volatility_target is not None and float(volatility_target) <= 0:
        raise ValueError("volatility target must be positive")
    if not 0 <= float(config.get("risk_controls", {}).get("max_gross_exposure", 1.0)) <= 1:
        raise ValueError("invalid maximum gross exposure")
    if float(config["costs"]["other_fee_rate_per_side"]) != 0 or float(config["costs"]["minimum_commission"]) != 0:
        raise ValueError("v1 engine does not support other fees or minimum commission")
    if lot_size < 1 or float(config["portfolio"]["initial_capital"]) <= 0:
        raise ValueError("invalid lot size or initial capital")
    summary_obj, summary_rows = read_dataset(run_dir / "summary.json", "backtest_summary")
    daily_obj, daily = read_dataset(run_dir / "daily.json", "backtest_daily")
    trades_obj, trades = read_dataset(run_dir / "trades.json", "backtest_trades")
    holdings_obj, holdings = read_dataset(run_dir / "holdings.json", "backtest_holdings")
    if len(summary_rows) != 1 or not daily:
        raise ValueError("backtest must contain one summary row and at least one daily row")
    summary = summary_rows[0]
    if summary_obj.get("run_id") != strategy["id"] or daily_obj.get("run_id") != strategy["id"] or trades_obj.get("run_id") != strategy["id"] or holdings_obj.get("run_id") != strategy["id"]:
        raise ValueError("run IDs do not match configuration")
    if summary_obj.get("config") != config:
        raise ValueError("summary does not preserve the exact run configuration")
    if summary_obj.get("universe", {}).get("membership_mode") != "current_filtered_universe_not_point_in_time":
        raise ValueError("universe limitation metadata missing")
    if summary_obj.get("universe", {}).get("minimum_history_observations") != config.get("universe", {}).get("minimum_history_observations", 0):
        raise ValueError("universe history filter metadata mismatch")
    previous_date = None
    previous_equity = None
    previous_benchmark_nav = None
    for i, row in enumerate(daily):
        day = row["date"]
        if not isinstance(day, str) or (previous_date is not None and day <= previous_date):
            raise ValueError(f"daily dates not strictly increasing at row {i}")
        previous_date = day
        if row["equity"] <= 0 or row["nav"] <= 0 or row["benchmark_nav"] <= 0:
            raise ValueError(f"non-positive equity/NAV at {day}")
        if row["cash"] < -1e-6 or row["holding_count"] < 0 or row["stale_holding_count"] < 0:
            raise ValueError(f"invalid portfolio state at {day}")
        if abs(row["nav"] - row["equity"] / float(config["portfolio"]["initial_capital"])) > 1e-8:
            raise ValueError(f"NAV does not reconcile with equity at {day}")
        if row["gross_exposure"] < -1e-8 or row["gross_exposure"] > 1 + 1e-8 or row["target_gross_exposure"] < 0 or row["target_gross_exposure"] > float(config.get("risk_controls", {}).get("max_gross_exposure", 1.0)) + 1e-8:
            raise ValueError(f"gross exposure outside allowed range at {day}")
        if abs(row["gross_exposure"] + row["cash_weight"] - 1) > 1e-8:
            raise ValueError(f"gross exposure and cash weight do not sum to one at {day}")
        if row["drawdown"] > 1e-9:
            raise ValueError(f"positive drawdown at {day}")
        if previous_equity is not None:
            expected_return = row["equity"] / previous_equity - 1
            if abs(row["daily_return"] - expected_return) > 1e-8:
                raise ValueError(f"daily return does not reconcile with equity at {day}")
            expected_turnover = row["traded_reference_notional"] / previous_equity
            if abs(row["turnover"] - expected_turnover) > 1e-8:
                raise ValueError(f"turnover does not reconcile with prior equity at {day}")
        if previous_benchmark_nav is not None:
            expected_benchmark_nav = previous_benchmark_nav * (1 + row["benchmark_daily_return"])
            if abs(row["benchmark_nav"] - expected_benchmark_nav) > 1e-8:
                raise ValueError(f"benchmark NAV does not reconcile at {day}")
        previous_equity = row["equity"]
        previous_benchmark_nav = row["benchmark_nav"]
    if daily[0]["daily_return"] != 0 or daily[0]["benchmark_daily_return"] != 0:
        raise ValueError("first backtest row must establish the initial NAV without a return")
    daily_by_date = {row["date"]: row for row in daily}
    holdings_by_date: dict[str, list[dict[str, Any]]] = {}
    for i, holding in enumerate(holdings):
        if holding["date"] not in daily_by_date:
            raise ValueError(f"holding references unknown date at row {i}")
        if holding["units"] <= 0 or abs(holding["units"] / lot_size - round(holding["units"] / lot_size)) > 1e-8:
            raise ValueError(f"holding quantity violates lot size at row {i}")
        if holding["stale"] not in {0, 1}:
            raise ValueError(f"invalid stale flag at holding row {i}")
        if abs(holding["market_value"] - holding["units"] * holding["mark_price"]) > 1e-6:
            raise ValueError(f"holding market value mismatch at row {i}")
        equity = daily_by_date[holding["date"]]["equity"]
        if abs(holding["weight"] - holding["market_value"] / equity) > 1e-8:
            raise ValueError(f"holding weight mismatch at row {i}")
        holdings_by_date.setdefault(holding["date"], []).append(holding)
    for day, daily_row in daily_by_date.items():
        rows = holdings_by_date.get(day, [])
        weights = sorted([row["weight"] for row in rows], reverse=True)
        if len(rows) != daily_row["holding_count"]:
            raise ValueError(f"holding count mismatch at {day}")
        if abs(sum(weights) - daily_row["gross_exposure"]) > 1e-8:
            raise ValueError(f"holdings do not reconcile with gross exposure at {day}")
        if abs(sum(weight * weight for weight in weights) - daily_row["hhi"]) > 1e-8:
            raise ValueError(f"HHI does not reconcile at {day}")
        if abs((weights[0] if weights else 0.0) - daily_row["top1_weight"]) > 1e-8:
            raise ValueError(f"top-1 weight does not reconcile at {day}")
        if abs(sum(weights[:3]) - daily_row["top3_weight"]) > 1e-8:
            raise ValueError(f"top-3 weight does not reconcile at {day}")
        if sum(row["stale"] for row in rows) != daily_row["stale_holding_count"]:
            raise ValueError(f"stale holding count mismatch at {day}")
    trade_dates = {row["date"] for row in daily}
    for i, trade in enumerate(trades):
        if trade["side"] not in {"buy", "sell"} or trade["date"] not in trade_dates or trade["date"] <= trade["signal_date"]:
            raise ValueError(f"invalid trade timing or side at trade {i}")
        if trade["quantity"] <= 0 or abs(trade["quantity"] / lot_size - round(trade["quantity"] / lot_size)) > 1e-8:
            raise ValueError(f"trade quantity violates lot size at trade {i}")
        expected_fill = trade["reference_open"] * (1 + costs["slippage_rate_per_side"] if trade["side"] == "buy" else 1 - costs["slippage_rate_per_side"])
        if abs(trade["fill_price"] - expected_fill) > 1e-8:
            raise ValueError(f"slippage fill price mismatch at trade {i}")
        if abs(trade["fill_notional"] - trade["quantity"] * trade["fill_price"]) > 1e-6:
            raise ValueError(f"fill notional mismatch at trade {i}")
        if abs(trade["reference_notional"] - trade["quantity"] * trade["reference_open"]) > 1e-6:
            raise ValueError(f"reference notional mismatch at trade {i}")
        if abs(trade["commission"] - trade["fill_notional"] * costs["commission_rate_per_side"]) > 1e-6:
            raise ValueError(f"commission mismatch at trade {i}")
        if abs(trade["slippage_cost"] - trade["quantity"] * abs(trade["fill_price"] - trade["reference_open"])) > 1e-6:
            raise ValueError(f"slippage cost mismatch at trade {i}")
    if summary["total_trades"] != len(trades) or summary["trading_days"] != len(daily):
        raise ValueError("summary counts do not reconcile")
    if abs(summary["total_return"] - (daily[-1]["nav"] - 1)) > 1e-8:
        raise ValueError("summary total return does not reconcile with NAV")
    if abs(summary["total_cost"] - (summary["total_commission"] + summary["total_slippage_cost"])) > 1e-6:
        raise ValueError("total cost does not reconcile")
    if abs(summary["final_equity"] - daily[-1]["equity"]) > 1e-6:
        raise ValueError("final equity does not reconcile")
    if summary["max_drawdown"] > 1e-9:
        raise ValueError("maximum drawdown must be non-positive")
    if abs(summary["max_drawdown"] - min(row["drawdown"] for row in daily)) > 1e-8:
        raise ValueError("maximum drawdown does not reconcile with daily drawdown")
    for summary_field, daily_field in [
        ("average_gross_exposure", "gross_exposure"), ("max_gross_exposure", "gross_exposure"),
        ("average_cash_weight", "cash_weight"), ("average_hhi", "hhi"),
        ("average_top1_weight", "top1_weight"), ("average_top3_weight", "top3_weight"),
        ("max_position_weight_observed", "top1_weight"),
    ]:
        expected = (max(row[daily_field] for row in daily) if summary_field.startswith("max_") else
                    statistics.fmean(row[daily_field] for row in daily))
        if abs(summary[summary_field] - expected) > 1e-8:
            raise ValueError(f"{summary_field} does not reconcile with daily data")
    if abs(summary["total_commission"] - sum(row["commission"] for row in daily)) > 1e-6:
        raise ValueError("commission total does not reconcile")
    if abs(summary["total_slippage_cost"] - sum(row["slippage_cost"] for row in daily)) > 1e-6:
        raise ValueError("slippage total does not reconcile")
    if abs(summary["total_turnover"] - sum(row["turnover"] for row in daily)) > 1e-8:
        raise ValueError("turnover total does not reconcile")
    return {"daily_rows": len(daily), "trade_count": len(trades), "holding_rows": len(holdings), "start_date": daily[0]["date"], "end_date": daily[-1]["date"]}


if __name__ == "__main__":
    run_id = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))["strategy"]["id"]
    print(json.dumps({"status": "success", **validate(Path("data/backtests") / run_id)}, ensure_ascii=False))
