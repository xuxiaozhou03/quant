#!/usr/bin/env python3
"""Validate robustness scenarios, period splits and baseline consistency."""
from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any

ROOT = Path("data/robustness")
CONFIG = Path("config/robustness.json")
BASE = Path("data/backtests/momentum_top10_monthly_v1/summary.json")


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
        for field, value in row.items():
            if value is None or isinstance(value, str):
                continue
            if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(float(value)):
                raise ValueError(f"{path}: non-finite {field} at row {index}")
        rows.append(row)
    return obj, rows


def validate() -> dict[str, int]:
    config = json.loads(CONFIG.read_text(encoding="utf-8"))
    _, scenarios = read_dataset(ROOT / "scenarios.json", "robustness_scenarios")
    _, periods = read_dataset(ROOT / "periods.json", "robustness_periods")
    _, states = read_dataset(ROOT / "market_states.json", "robustness_market_states")
    _, years = read_dataset(ROOT / "calendar_years.json", "robustness_calendar_years")
    definitions = json.loads((ROOT / "definitions.json").read_text(encoding="utf-8"))
    if definitions.get("status") != "robustness_diagnostic_not_strategy_validation":
        raise ValueError("robustness outputs must not claim strategy validation")
    if definitions.get("out_of_sample_interpretation") != config["out_of_sample_interpretation"]:
        raise ValueError("out-of-sample caveat missing")
    expected_count = len(config["parameter_scenarios"]["holdings_counts"]) * len(config["parameter_scenarios"]["cost_profiles"])
    if len(scenarios) != expected_count or len({row["scenario_id"] for row in scenarios}) != len(scenarios):
        raise ValueError("scenario coverage or IDs do not reconcile")
    start_dates = {row["start_date"] for row in scenarios}
    end_dates = {row["end_date"] for row in scenarios}
    if len(start_dates) != 1 or len(end_dates) != 1:
        raise ValueError("parameter scenarios do not share common start/end dates")
    for row in scenarios:
        if row["valid_pairs"] if "valid_pairs" in row else False:
            raise ValueError("unexpected field")
        if row["total_return"] <= -1 or row["max_drawdown"] > 1e-9:
            raise ValueError("invalid scenario return or drawdown")
    expected_periods = [item["id"] for item in config["splits"]]
    if [row["period"] for row in periods] != expected_periods:
        raise ValueError("period splits do not match configuration order")
    for split, row in zip(config["splits"], periods):
        if row["start"] != split["start"] or row["end"] != split["end"] or row["valid_days"] < 1:
            raise ValueError("period date/sample mismatch")
    if not states or not years:
        raise ValueError("market-state and calendar-year diagnostics must not be empty")
    for row in states:
        if row["valid_days"] < 1 or not -1 <= row["positive_day_ratio"] <= 1:
            raise ValueError("invalid market-state statistics")
    for row in years:
        if row["valid_days"] < 1 or row["max_drawdown"] > 1e-9:
            raise ValueError("invalid calendar-year statistics")

    base_obj = json.loads(BASE.read_text(encoding="utf-8"))
    base_row = dict(zip(base_obj["fields"], base_obj["data"][0]))
    base_scenario = next(row for row in scenarios if row["holdings_count"] == 10 and row["cost_profile"] == "base")
    for field in ("total_return", "annualized_return", "max_drawdown", "sharpe", "total_turnover", "total_trades", "total_cost"):
        if abs(base_scenario[field] - base_row[field]) > 1e-8:
            raise ValueError(f"base scenario does not match stage-5 baseline: {field}")
    return {"scenarios": len(scenarios), "periods": len(periods), "market_states": len(states), "calendar_years": len(years)}


if __name__ == "__main__":
    print(json.dumps({"status": "success", **validate()}, ensure_ascii=False))
