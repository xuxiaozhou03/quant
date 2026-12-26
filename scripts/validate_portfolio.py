#!/usr/bin/env python3
"""Validate portfolio scenario runs and concentration/correlation diagnostics."""
from __future__ import annotations

import json
import math
import statistics
from pathlib import Path
from typing import Any

from validate_backtest import validate as validate_backtest

ROOT = Path("data/portfolio")
CONFIG = Path("config/portfolio.json")


def read_dataset(path: Path, expected: str) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    obj = json.loads(path.read_text(encoding="utf-8"))
    if obj.get("schema_version") != 1 or obj.get("dataset") != expected:
        raise ValueError(f"{path}: invalid dataset schema")
    fields, data = obj.get("fields"), obj.get("data")
    if not isinstance(fields, list) or len(fields) != len(set(fields)) or not isinstance(data, list):
        raise ValueError(f"{path}: invalid fields/data")
    rows = []
    for index, values in enumerate(data):
        if len(values) != len(fields):
            raise ValueError(f"{path}: row {index} width mismatch")
        row = dict(zip(fields, values))
        for key, value in row.items():
            if value is None or isinstance(value, str):
                continue
            if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(float(value)):
                raise ValueError(f"{path}: non-finite {key} at row {index}")
        rows.append(row)
    return obj, rows


def validate() -> dict[str, int]:
    config = json.loads(CONFIG.read_text(encoding="utf-8"))
    _, scenarios = read_dataset(ROOT / "scenarios.json", "portfolio_scenarios")
    _, correlations = read_dataset(ROOT / "correlations.json", "portfolio_correlations")
    _, periods = read_dataset(ROOT / "periods.json", "portfolio_periods")
    definitions = json.loads((ROOT / "definitions.json").read_text(encoding="utf-8"))
    expected_ids = {item["id"] for item in config["scenarios"]}
    if definitions.get("status") != "exploratory_portfolio_overlay_not_strategy_validation":
        raise ValueError("portfolio outputs must remain exploratory")
    if set(row["scenario_id"] for row in scenarios) != expected_ids:
        raise ValueError("portfolio scenario coverage mismatch")
    if definitions.get("scenario_count") != len(expected_ids):
        raise ValueError("portfolio scenario count metadata mismatch")
    if definitions.get("period_rows") != len(periods):
        raise ValueError("portfolio period metadata mismatch")
    expected_period_ids = {item["id"] for item in config["splits"]}
    if len(periods) != len(expected_ids) * len(expected_period_ids):
        raise ValueError("portfolio period coverage mismatch")
    correlations_by_scenario: dict[str, list[dict[str, Any]]] = {}
    for row in correlations:
        if row["scenario_id"] not in expected_ids or row["holding_count"] < 0 or row["valid_pair_count"] < 0:
            raise ValueError("invalid correlation row")
        value = row["average_pairwise_correlation"]
        if value is not None and not -1 <= value <= 1:
            raise ValueError("pairwise correlation outside [-1, 1]")
        correlations_by_scenario.setdefault(row["scenario_id"], []).append(row)

    for scenario_row in scenarios:
        scenario_id = scenario_row["scenario_id"]
        run_dir = Path("data/backtests") / scenario_id
        summary_obj, summary_rows = read_dataset(run_dir / "summary.json", "backtest_summary")
        if len(summary_rows) != 1:
            raise ValueError(f"{scenario_id}: missing single summary row")
        run_config = summary_obj.get("config")
        if not isinstance(run_config, dict):
            raise ValueError(f"{scenario_id}: run config missing")
        validate_backtest(run_dir, config_override=run_config)
        if run_config["strategy"]["weighting"] != scenario_row["weighting"]:
            raise ValueError(f"{scenario_id}: weighting mismatch")
        if run_config["strategy"]["holdings_count"] != config["holdings_count"] or abs(run_config["strategy"]["max_position_weight"] - config["max_position_weight"]) > 1e-12:
            raise ValueError(f"{scenario_id}: portfolio constraints mismatch")
        if run_config["strategy"].get("risk_measure") != scenario_row["risk_measure"]:
            raise ValueError(f"{scenario_id}: risk measure mismatch")
        if run_config["strategy"].get("volatility_target_annualized") != scenario_row["volatility_target_annualized"]:
            raise ValueError(f"{scenario_id}: volatility target mismatch")
        if run_config["strategy"].get("max_turnover_per_rebalance") != scenario_row["max_turnover_per_rebalance"]:
            raise ValueError(f"{scenario_id}: turnover cap mismatch")
        cost_profile = scenario_row["cost_profile"]
        if cost_profile not in config["cost_profiles"]:
            raise ValueError(f"{scenario_id}: unknown cost profile")
        expected_costs = config["cost_profiles"][cost_profile]
        if abs(run_config["costs"]["commission_rate_per_side"] - expected_costs["commission_rate_per_side"]) > 1e-12 or abs(run_config["costs"]["slippage_rate_per_side"] - expected_costs["slippage_rate_per_side"]) > 1e-12:
            raise ValueError(f"{scenario_id}: cost profile mismatch")
        if bool(run_config.get("risk_controls", {}).get("enabled")) != bool(scenario_row["drawdown_guard"]):
            raise ValueError(f"{scenario_id}: drawdown guard mismatch")
        result = summary_rows[0]
        for field in (
            "total_return", "annualized_return", "annualized_volatility", "sharpe",
            "max_drawdown", "benchmark_total_return", "excess_total_return",
            "total_turnover", "total_trades", "total_cost", "average_gross_exposure",
            "average_cash_weight", "average_hhi", "average_top1_weight", "average_top3_weight",
            "max_position_weight_observed",
        ):
            left, right = scenario_row[field], result[field]
            if left is None and right is None:
                continue
            if left is None or right is None or abs(left - right) > 1e-8:
                raise ValueError(f"{scenario_id}: summary mismatch for {field}")
        rows = correlations_by_scenario.get(scenario_id, [])
        valid = [row["average_pairwise_correlation"] for row in rows if row["average_pairwise_correlation"] is not None]
        expected_corr = statistics.fmean(valid) if valid else None
        actual_corr = scenario_row["average_pairwise_correlation"]
        expected_pairs = statistics.fmean([row["valid_pair_count"] for row in rows]) if rows else 0.0
        if abs(scenario_row["average_valid_correlation_pairs"] - expected_pairs) > 1e-8:
            raise ValueError(f"{scenario_id}: average correlation pair count mismatch")
        if expected_corr is None:
            if actual_corr is not None:
                raise ValueError(f"{scenario_id}: unexpected average correlation")
        elif actual_corr is None or abs(actual_corr - expected_corr) > 1e-8:
            raise ValueError(f"{scenario_id}: average correlation mismatch")
    for scenario_id in expected_ids:
        scenario_periods = [row for row in periods if row["scenario_id"] == scenario_id]
        if {row["period"] for row in scenario_periods} != expected_period_ids:
            raise ValueError(f"{scenario_id}: missing period split")
        for row in scenario_periods:
            split = next(item for item in config["splits"] if item["id"] == row["period"])
            if row["start"] != split["start"] or row["end"] != split["end"]:
                raise ValueError(f"{scenario_id}: period date mismatch")
            if row["valid_days"] < 1 or row["max_drawdown"] > 1e-9:
                raise ValueError(f"{scenario_id}: invalid period metrics")
    return {"scenarios": len(scenarios), "correlation_observations": len(correlations), "period_rows": len(periods)}


if __name__ == "__main__":
    print(json.dumps({"status": "success", **validate()}, ensure_ascii=False))
