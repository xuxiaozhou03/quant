#!/usr/bin/env python3
"""Validate exploratory signal-research outputs."""
from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any

ROOT = Path("data/research/signal_study")


def read_dataset(path: Path, expected: str) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    obj = json.loads(path.read_text(encoding="utf-8"))
    if obj.get("schema_version") != 1 or obj.get("dataset") != expected:
        raise ValueError(f"{path}: wrong schema version or dataset")
    fields, data = obj.get("fields"), obj.get("data")
    if not isinstance(fields, list) or len(fields) != len(set(fields)) or not isinstance(data, list):
        raise ValueError(f"{path}: invalid fields/data")
    rows = []
    for index, values in enumerate(data):
        if not isinstance(values, list) or len(values) != len(fields):
            raise ValueError(f"{path}: row {index} width mismatch")
        row = dict(zip(fields, values))
        for field, value in row.items():
            if value is None or isinstance(value, str):
                continue
            if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(float(value)):
                raise ValueError(f"{path}: non-finite value in {field} row {index}")
        rows.append(row)
    return obj, rows


def validate() -> dict[str, int]:
    summary_obj, summary = read_dataset(ROOT / "summary.json", "signal_summary")
    state_obj, states = read_dataset(ROOT / "market_states.json", "market_state_signal_summary")
    risk_obj, risks = read_dataset(ROOT / "risk_filters.json", "risk_filter_summary")
    definitions = json.loads((ROOT / "definitions.json").read_text(encoding="utf-8"))
    catalogue = json.loads(Path("research/hypotheses.json").read_text(encoding="utf-8"))
    expected_ids = {item["id"] for item in catalogue["hypotheses"]}
    if definitions.get("version") != 1 or definitions.get("status") != "exploratory_not_validated":
        raise ValueError("signal research must remain explicitly exploratory")
    if set(definitions.get("hypothesis_ids", [])) != expected_ids:
        raise ValueError("signal research hypothesis coverage does not match catalogue")
    if definitions.get("valuation_predictors_lag_observations", 0) < 1:
        raise ValueError("valuation predictors must be lagged")
    if definitions.get("forward_return") != "close[i+h] / open[i+1] - 1; h is the 1/5/20/60-th subsequent ETF observation.":
        raise ValueError("unexpected forward-return definition")
    if summary_obj.get("universe", {}).get("membership_mode") != "current_filtered_universe_not_point_in_time":
        raise ValueError("universe bias metadata missing")
    for row in summary:
        if row["hypothesis_id"] not in expected_ids:
            raise ValueError("signal summary references unknown hypothesis")
        if row["horizon"] not in {1, 5, 20, 60} or row["valid_dates"] < 1 or row["valid_pairs"] < 30:
            raise ValueError("invalid signal summary sample counts or horizon")
        for field in ("mean_daily_rank_ic", "median_daily_rank_ic", "positive_ic_date_ratio"):
            value = row[field]
            if value is not None and not -1 <= value <= 1:
                raise ValueError(f"{field} outside [-1, 1]")
    for row in states:
        if row["horizon"] not in {5, 20, 60} or row["valid_dates"] < 1 or row["valid_pairs"] < 30:
            raise ValueError("invalid market-state summary")
        if row["market_state"] == "insufficient":
            raise ValueError("insufficient state must not be aggregated")
    for row in risks:
        if row["horizon"] not in {5, 20, 60} or row["valid_dates"] < 1 or row["valid_pairs"] < 30:
            raise ValueError("invalid risk-filter summary")
        if row["mean_filtered_count"] <= 0:
            raise ValueError("risk-filter group is empty")
    return {"signal_summaries": len(summary), "market_state_summaries": len(states), "risk_filter_summaries": len(risks)}


if __name__ == "__main__":
    print(json.dumps({"status": "success", **validate()}, ensure_ascii=False))
