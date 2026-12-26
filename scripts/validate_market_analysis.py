#!/usr/bin/env python3
"""Validate market-analysis compact datasets and business invariants."""
from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any

ROOT = Path("data/analysis")


def load_dataset(path: Path, expected_dataset: str) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    obj = json.loads(path.read_text(encoding="utf-8"))
    if obj.get("schema_version") != 1 or obj.get("dataset") != expected_dataset:
        raise ValueError(f"{path}: unsupported schema_version or dataset")
    fields, data = obj.get("fields"), obj.get("data")
    if not isinstance(fields, list) or not fields or len(fields) != len(set(fields)):
        raise ValueError(f"{path}: fields must be a non-empty unique array")
    if not isinstance(data, list):
        raise ValueError(f"{path}: data must be an array")
    rows = []
    for index, values in enumerate(data):
        if not isinstance(values, list) or len(values) != len(fields):
            raise ValueError(f"{path}: row {index} width mismatch")
        row = dict(zip(fields, values))
        for field, value in row.items():
            if value is None or isinstance(value, str):
                continue
            if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(float(value)):
                raise ValueError(f"{path}: {field} row {index} is not finite numeric/null")
        rows.append(row)
    return obj, rows


def validate_market_daily(path: Path) -> int:
    obj, rows = load_dataset(path, "market_daily")
    previous = None
    for index, row in enumerate(rows):
        day = row.get("date")
        if not isinstance(day, str) or len(day) != 10 or (previous is not None and day <= previous):
            raise ValueError(f"{path}: invalid or non-increasing date at row {index}")
        previous = day
        for window in (1, 5, 20, 60):
            prefix = f"return_{window}d"
            count = row[f"{prefix}_count"]
            breadth_count = (
                row[f"{prefix}_advancers"] + row[f"{prefix}_decliners"] + row[f"{prefix}_unchanged"]
            )
            if count < 0 or count != int(count) or breadth_count != count:
                raise ValueError(f"{path}: {prefix} breadth counts do not reconcile at row {index}")
            for suffix in ("advancing_ratio", "declining_ratio", "unchanged_ratio"):
                ratio = row[f"{prefix}_{suffix}"]
                if count == 0 and ratio is not None:
                    raise ValueError(f"{path}: {prefix}_{suffix} must be null for zero samples")
                if ratio is not None and not 0 <= ratio <= 1:
                    raise ValueError(f"{path}: {prefix}_{suffix} outside [0, 1]")
            values = [row[f"{prefix}_{suffix}"] for suffix in ("p10", "p25", "median", "p75", "p90")]
            valid = [value for value in values if value is not None]
            if valid != sorted(valid):
                raise ValueError(f"{path}: {prefix} quantiles are not monotonic")
        risk_history_count = row["risk_history_valid_count"]
        if risk_history_count < 0 or risk_history_count != int(risk_history_count):
            raise ValueError(f"{path}: invalid risk history sample count")
        if row["trend_state"] not in {"strong", "weak", "mixed", "insufficient"}:
            raise ValueError(f"{path}: invalid trend state")
        if row["risk_state"] not in {"high", "normal", "low", "insufficient"}:
            raise ValueError(f"{path}: invalid risk state")
        if row["market_state"] != "insufficient" and row["market_state"] != f"{row['trend_state']}_{row['risk_state']}_risk":
            raise ValueError(f"{path}: combined market state does not match components")
        pair_count = row["return_20d_volatility_20d_pair_count"]
        correlation = row["return_20d_volatility_20d_correlation"]
        if pair_count < 0 or pair_count != int(pair_count):
            raise ValueError(f"{path}: invalid return/risk pair count")
        if pair_count < 30 and correlation is not None:
            raise ValueError(f"{path}: correlation must be null with fewer than 30 pairs")
        if correlation is not None and not -1.0000001 <= correlation <= 1.0000001:
            raise ValueError(f"{path}: correlation outside [-1, 1]")
    if not rows:
        raise ValueError(f"{path}: market daily output is empty")
    universe = obj.get("universe", {})
    if universe.get("membership_mode") != "current_filtered_universe_not_point_in_time":
        raise ValueError(f"{path}: universe limitation metadata missing")
    return len(rows)


def validate_latest_panel(path: Path) -> int:
    obj, rows = load_dataset(path, "etf_latest")
    codes = [row.get("code") for row in rows]
    if any(not isinstance(code, str) or not code for code in codes) or len(codes) != len(set(codes)):
        raise ValueError(f"{path}: missing or duplicate ETF code")
    feature_date = obj.get("feature_date")
    if not isinstance(feature_date, str) or any(row.get("feature_date") != feature_date for row in rows):
        raise ValueError(f"{path}: ETF panel rows do not share global feature_date")
    if obj.get("universe", {}).get("membership_mode") != "current_filtered_universe_not_point_in_time":
        raise ValueError(f"{path}: universe limitation metadata missing")
    return len(rows)


def validate_index_valuation(path: Path) -> int:
    obj, rows = load_dataset(path, "index_valuation_latest")
    index_codes = [row.get("index_code") for row in rows]
    if any(not isinstance(code, str) or not code for code in index_codes) or len(index_codes) != len(set(index_codes)):
        raise ValueError(f"{path}: missing or duplicate index code")
    for row in rows:
        if row.get("valuation_level") != "tracking_index":
            raise ValueError(f"{path}: valuation level must be tracking_index")
        for kind in ("pe", "pb", "ps"):
            for metric in ("percentile", "change_20d"):
                count = row[f"{kind}_{metric}_return_20d_pair_count"]
                corr = row[f"{kind}_{metric}_return_20d_correlation"]
                if count < 0 or count != int(count):
                    raise ValueError(f"{path}: invalid {kind} {metric} pair count")
                if count < 30 and corr is not None:
                    raise ValueError(f"{path}: {kind} {metric} correlation must be null with fewer than 30 pairs")
                if corr is not None and not -1.0000001 <= corr <= 1.0000001:
                    raise ValueError(f"{path}: {kind} {metric} correlation outside [-1, 1]")
    if obj.get("universe", {}).get("membership_mode") != "current_filtered_universe_not_point_in_time":
        raise ValueError(f"{path}: universe limitation metadata missing")
    return len(rows)


if __name__ == "__main__":
    daily = validate_market_daily(ROOT / "market" / "daily.json")
    panel = validate_latest_panel(ROOT / "etf" / "latest.json")
    indexes = validate_index_valuation(ROOT / "index" / "valuation_latest.json")
    definitions = json.loads((ROOT / "metadata" / "analysis_definitions.json").read_text(encoding="utf-8"))
    if definitions.get("version") != 1:
        raise ValueError("unsupported analysis definitions version")
    coverage = definitions.get("coverage", {})
    if coverage.get("etf_latest_panel_rows") != panel or coverage.get("index_valuation_rows") != indexes:
        raise ValueError("analysis coverage metadata does not match generated datasets")
    if coverage.get("tracked_etfs_without_index_valuation_history") != coverage.get("etf_latest_panel_rows", 0) - indexes:
        raise ValueError("index valuation coverage counts do not reconcile")
    config = json.loads(Path("config/market_analysis.json").read_text(encoding="utf-8"))
    if config.get("version") != 1 or definitions.get("configuration") != config:
        raise ValueError("analysis definitions do not match the versioned configuration")
    trend = config.get("trend", {})
    risk = config.get("risk", {})
    correlation_config = config.get("correlation", {})
    strength = config.get("strength", {})
    if trend.get("minimum_valid_etfs", 0) < 1:
        raise ValueError("invalid trend minimum sample")
    if not 0 <= trend.get("weak_advancing_ratio_lte", -1) < trend.get("strong_advancing_ratio_gte", 0) <= 1:
        raise ValueError("invalid trend breadth thresholds")
    if risk.get("lookback_market_dates", 0) < risk.get("minimum_valid_history", 1):
        raise ValueError("invalid risk lookback configuration")
    if not 0 <= risk.get("low_percentile_lte", -1) < risk.get("high_percentile_gte", 0) <= 100:
        raise ValueError("invalid risk percentile thresholds")
    if correlation_config.get("minimum_pairs", 0) < 2:
        raise ValueError("invalid correlation minimum pairs")
    if strength.get("rank_change_lookback_observations", 0) < 1 or strength.get("top_quintile_persistence_market_dates", 0) < 1:
        raise ValueError("invalid ETF strength lookback configuration")
    if not 0 < strength.get("top_quintile_fraction", 0) <= 1:
        raise ValueError("invalid ETF top-quintile fraction")
    print(json.dumps({"status": "success", "market_dates": daily, "latest_etfs": panel, "index_valuations": indexes}, ensure_ascii=False))
