#!/usr/bin/env python3
"""Exploratory forward-return research for the approved hypothesis catalogue."""
from __future__ import annotations

import json
import math
import statistics
import sys
from pathlib import Path
from typing import Any

DATA = Path("data")
FEATURES = DATA / "features" / "etf"
KLINES = DATA / "klines"
OUTPUT = DATA / "research" / "signal_study"
MIN_PAIRS = 30
HORIZONS = (1, 5, 20, 60)
TOP_FRACTION = 0.2
RISK_FILTER_FRACTION = 0.5


def read_compact(path: Path) -> tuple[list[str], list[dict[str, Any]]]:
    obj = json.loads(path.read_text(encoding="utf-8"))
    fields, data = obj.get("fields"), obj.get("data")
    if not isinstance(fields, list) or not isinstance(data, list):
        raise ValueError(f"{path}: invalid compact dataset")
    rows = []
    for i, values in enumerate(data):
        if not isinstance(values, list) or len(values) != len(fields):
            raise ValueError(f"{path}: row {i} width mismatch")
        rows.append(dict(zip(fields, values)))
    return fields, rows


def finite(value: Any) -> float | None:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    value = float(value)
    return value if math.isfinite(value) else None


def average_ranks(values: list[float]) -> list[float]:
    order = sorted(range(len(values)), key=lambda i: (values[i], i))
    ranks = [0.0] * len(values)
    cursor = 0
    while cursor < len(order):
        end = cursor + 1
        while end < len(order) and values[order[end]] == values[order[cursor]]:
            end += 1
        average_rank = ((cursor + 1) + end) / 2
        for position in range(cursor, end):
            ranks[order[position]] = average_rank
        cursor = end
    return ranks


def pearson(left: list[float], right: list[float]) -> float | None:
    if len(left) != len(right) or len(left) < 2:
        return None
    mean_left, mean_right = statistics.fmean(left), statistics.fmean(right)
    covariance = sum((x - mean_left) * (y - mean_right) for x, y in zip(left, right))
    variance_left = sum((x - mean_left) ** 2 for x in left)
    variance_right = sum((y - mean_right) ** 2 for y in right)
    denominator = math.sqrt(variance_left * variance_right)
    return covariance / denominator if denominator else None


def spearman(scores: list[float], returns: list[float]) -> float | None:
    if len(scores) < MIN_PAIRS:
        return None
    return pearson(average_ranks(scores), average_ranks(returns))


def quantile(values: list[float], p: float) -> float | None:
    if not values:
        return None
    ordered = sorted(values)
    position = (len(ordered) - 1) * p
    lo, hi = math.floor(position), math.ceil(position)
    if lo == hi:
        return ordered[lo]
    weight = position - lo
    return ordered[lo] * (1 - weight) + ordered[hi] * weight


def forward_returns(kline_rows: list[dict[str, Any]], date_index: dict[str, int], signal_date: str) -> dict[int, float | None]:
    index = date_index.get(signal_date)
    if index is None:
        return {h: None for h in HORIZONS}
    result: dict[int, float | None] = {}
    for horizon in HORIZONS:
        entry_index, exit_index = index + 1, index + horizon
        if exit_index >= len(kline_rows):
            result[horizon] = None
            continue
        entry = finite(kline_rows[entry_index].get("open"))
        exit_price = finite(kline_rows[exit_index].get("close"))
        result[horizon] = exit_price / entry - 1 if entry and entry > 0 and exit_price and exit_price > 0 else None
    return result


def build_records(etfs: list[dict[str, Any]]) -> tuple[dict[str, list[dict[str, Any]]], list[str]]:
    feature_sets: dict[str, list[dict[str, Any]]] = {}
    kline_sets: dict[str, tuple[list[dict[str, Any]], dict[str, int]]] = {}
    date_counts: dict[str, int] = {}
    all_dates: set[str] = set()
    for etf in etfs:
        code = str(etf["code"])
        feature_path = FEATURES / f"{code}.json"
        kline_path = KLINES / f"{code}.json"
        if not feature_path.is_file() or not kline_path.is_file():
            continue
        _, feature_rows = read_compact(feature_path)
        _, kline_rows = read_compact(kline_path)
        feature_rows.sort(key=lambda row: row["date"])
        kline_rows.sort(key=lambda row: row["date"])
        feature_sets[code] = feature_rows
        kline_sets[code] = (kline_rows, {row["date"]: i for i, row in enumerate(kline_rows)})
        for row in feature_rows:
            day = row["date"]
            all_dates.add(day)
            date_counts.setdefault(day, 0)
            if finite(row.get("return_20d")) is not None:
                date_counts[day] += 1

    market_dates = sorted(all_dates)
    date_positions = {day: i for i, day in enumerate(market_dates)}
    records_by_date: dict[str, list[dict[str, Any]]] = {}
    for code, feature_rows in feature_sets.items():
        kline_rows, kline_index = kline_sets[code]
        feature_by_day = {row["date"]: row for row in feature_rows}
        rank_flags: list[int] = []
        for day in market_dates:
            feature = feature_by_day.get(day)
            rank = finite(feature.get("return_20d_rank")) if feature else None
            count = date_counts[day]
            rank_flags.append(1 if rank is not None and count and rank <= math.ceil(count * TOP_FRACTION) else 0)
        prefix = [0]
        for flag in rank_flags:
            prefix.append(prefix[-1] + flag)

        for i, feature in enumerate(feature_rows):
            day = feature["date"]
            position = date_positions.get(day)
            if position is None:
                continue
            previous5 = feature_rows[i - 5] if i >= 5 else None
            previous1 = feature_rows[i - 1] if i >= 1 else None
            start = max(0, position - 19)
            persistence = prefix[position + 1] - prefix[start]
            rank_now = finite(feature.get("return_20d_rank"))
            rank_old = finite(previous5.get("return_20d_rank")) if previous5 else None
            momentum_now = finite(feature.get("return_20d"))
            momentum_old = finite(previous5.get("return_20d")) if previous5 else None
            signals: dict[str, float | None] = {
                "return_20d_rank_score": -rank_now if rank_now is not None else None,
                "return_60d_rank_score": -finite(feature.get("return_60d_rank")) if finite(feature.get("return_60d_rank")) is not None else None,
                "top_quintile_persistence_20d": float(persistence),
                "return_20d_rank_change_5d": rank_old - rank_now if rank_old is not None and rank_now is not None else None,
                "return_20d_momentum_change_5d": momentum_now - momentum_old if momentum_now is not None and momentum_old is not None else None,
                "return_1d_rank_score": -finite(feature.get("return_1d_rank")) if finite(feature.get("return_1d_rank")) is not None else None,
                "volatility_20d_risk_score": -finite(feature.get("volatility_20d")) if finite(feature.get("volatility_20d")) is not None else None,
                "downside_volatility_20d_risk_score": -finite(feature.get("downside_volatility_20d")) if finite(feature.get("downside_volatility_20d")) is not None else None,
                "max_drawdown_60d_risk_score": finite(feature.get("max_drawdown_60d")),
            }
            for kind in ("pe", "pb", "ps"):
                for metric in ("percentile", "change_20d"):
                    value = finite(previous1.get(f"{kind}_{metric}")) if previous1 else None
                    signals[f"{kind}_{metric}_lag1"] = value

            labels = forward_returns(kline_rows, kline_index, day)
            record = {
                "code": code,
                "signals": signals,
                "labels": labels,
                "return_20d_rank": rank_now,
                "volatility_20d": finite(feature.get("volatility_20d")),
                "downside_volatility_20d": finite(feature.get("downside_volatility_20d")),
                "max_drawdown_60d": finite(feature.get("max_drawdown_60d")),
            }
            records_by_date.setdefault(day, []).append(record)
    return records_by_date, market_dates


def evaluate_cross_section(items: list[dict[str, Any]], signal_key: str, horizon: int) -> dict[str, float | int] | None:
    valid = []
    for item in items:
        score = finite(item["signals"].get(signal_key))
        future = finite(item["labels"].get(horizon))
        if score is not None and future is not None:
            valid.append((item["code"], score, future))
    if len(valid) < MIN_PAIRS:
        return None
    scores = [item[1] for item in valid]
    returns = [item[2] for item in valid]
    group_size = max(1, math.ceil(len(valid) * TOP_FRACTION))
    ordered = sorted(valid, key=lambda item: (item[1], item[0]))
    bottom = [item[2] for item in ordered[:group_size]]
    top = [item[2] for item in ordered[-group_size:]]
    market_mean = statistics.fmean(returns)
    top_mean, bottom_mean = statistics.fmean(top), statistics.fmean(bottom)
    return {
        "count": len(valid),
        "rank_ic": spearman(scores, returns),
        "market_mean": market_mean,
        "top_mean": top_mean,
        "bottom_mean": bottom_mean,
        "spread": top_mean - bottom_mean,
        "top_excess": top_mean - market_mean,
        "top_hit_ratio": sum(value > 0 for value in top) / len(top),
        "top_count": len(top),
        "bottom_count": len(bottom),
    }


def aggregate_daily(results: list[dict[str, Any]]) -> dict[str, Any]:
    if not results:
        return {}
    def mean(field: str) -> float | None:
        values = [finite(item.get(field)) for item in results]
        values = [value for value in values if value is not None]
        return statistics.fmean(values) if values else None
    def median(field: str) -> float | None:
        values = [finite(item.get(field)) for item in results]
        values = [value for value in values if value is not None]
        return statistics.median(values) if values else None
    ic_values = [finite(item.get("rank_ic")) for item in results]
    ic_values = [value for value in ic_values if value is not None]
    return {
        "valid_dates": len(results),
        "valid_pairs": sum(int(item["count"]) for item in results),
        "mean_cross_section_count": statistics.fmean(int(item["count"]) for item in results),
        "mean_daily_rank_ic": mean("rank_ic"),
        "median_daily_rank_ic": median("rank_ic"),
        "positive_ic_date_ratio": sum(value > 0 for value in ic_values) / len(ic_values) if ic_values else None,
        "mean_daily_market_return": mean("market_mean"),
        "mean_daily_top_group_return": mean("top_mean"),
        "mean_daily_bottom_group_return": mean("bottom_mean"),
        "mean_daily_top_bottom_spread": mean("spread"),
        "mean_daily_top_excess": mean("top_excess"),
        "mean_daily_top_hit_ratio": mean("top_hit_ratio"),
        "p10_daily_spread": quantile([float(item["spread"]) for item in results], 0.1),
        "p90_daily_spread": quantile([float(item["spread"]) for item in results], 0.9),
    }


def build() -> dict[str, Any]:
    _, etfs = read_compact(DATA / "etf" / "list.json")
    records_by_date, market_dates = build_records(etfs)
    _, market_rows = read_compact(DATA / "analysis" / "market" / "daily.json")
    market_state_by_date = {row["date"]: row.get("market_state") for row in market_rows}

    specs = [
        ("H01", "return_20d_rank_score", (5, 20, 60)),
        ("H01", "return_60d_rank_score", (5, 20, 60)),
        ("H02", "top_quintile_persistence_20d", (5, 20, 60)),
        ("H03", "return_20d_rank_change_5d", (5, 20)),
        ("H03", "return_20d_momentum_change_5d", (5, 20)),
        ("H04", "return_1d_rank_score", (1, 5)),
        ("H07", "pe_percentile_lag1", (20, 60)),
        ("H07", "pe_change_20d_lag1", (20, 60)),
        ("H07", "pb_percentile_lag1", (20, 60)),
        ("H07", "pb_change_20d_lag1", (20, 60)),
        ("H07", "ps_percentile_lag1", (20, 60)),
        ("H07", "ps_change_20d_lag1", (20, 60)),
    ]
    daily_results: dict[tuple[str, str, int], list[dict[str, Any]]] = {
        (hypothesis, predictor, horizon): []
        for hypothesis, predictor, horizons in specs for horizon in horizons
    }
    state_results: dict[tuple[str, int], list[dict[str, Any]]] = {}
    risk_results: dict[tuple[str, int], list[dict[str, Any]]] = {}

    for day in market_dates:
        items = records_by_date.get(day, [])
        for hypothesis, predictor, horizons in specs:
            for horizon in horizons:
                result = evaluate_cross_section(items, predictor, horizon)
                if result is not None:
                    daily_results[(hypothesis, predictor, horizon)].append(result)

        state = market_state_by_date.get(day)
        if state and state != "insufficient":
            for horizon in (5, 20, 60):
                momentum_items = [
                    item for item in items
                    if item["return_20d_rank"] is not None
                    and item["labels"].get(horizon) is not None
                ]
                if len(momentum_items) < MIN_PAIRS:
                    continue
                ordered = sorted(momentum_items, key=lambda item: (item["return_20d_rank"], item["code"]))
                top_n = max(1, math.ceil(len(momentum_items) * TOP_FRACTION))
                top = [item["labels"][horizon] for item in ordered[:top_n]]
                market = [item["labels"][horizon] for item in momentum_items]
                state_results.setdefault((state, horizon), []).append({
                    "count": len(momentum_items),
                    "top_mean": statistics.fmean(top),
                    "market_mean": statistics.fmean(market),
                    "top_excess": statistics.fmean(top) - statistics.fmean(market),
                })

        # Risk filters are evaluated only inside the date-T top momentum quintile.
        for horizon in (5, 20, 60):
            momentum_items = [
                item for item in items
                if item["return_20d_rank"] is not None and item["labels"].get(horizon) is not None
            ]
            if len(momentum_items) < MIN_PAIRS:
                continue
            ordered = sorted(momentum_items, key=lambda item: (item["return_20d_rank"], item["code"]))
            momentum_top = ordered[:max(1, math.ceil(len(ordered) * TOP_FRACTION))]
            for predictor, score_key, higher_is_lower_risk in (
                ("volatility_20d", "volatility_20d_risk_score", True),
                ("downside_volatility_20d", "downside_volatility_20d_risk_score", True),
                ("max_drawdown_60d", "max_drawdown_60d_risk_score", True),
            ):
                valid = [
                    item for item in momentum_top
                    if finite(item["signals"].get(score_key)) is not None
                ]
                if len(valid) < MIN_PAIRS:
                    continue
                safe = sorted(valid, key=lambda item: (-float(item["signals"][score_key]), item["code"]))
                filtered = safe[:max(1, math.ceil(len(safe) * RISK_FILTER_FRACTION))]
                filtered_returns = [float(item["labels"][horizon]) for item in filtered]
                unfiltered_returns = [float(item["labels"][horizon]) for item in valid]
                all_market = [float(item["labels"][horizon]) for item in momentum_items]
                risk_results.setdefault((predictor, horizon), []).append({
                    "count": len(valid),
                    "filtered_count": len(filtered),
                    "filtered_mean": statistics.fmean(filtered_returns),
                    "unfiltered_mean": statistics.fmean(unfiltered_returns),
                    "filter_delta": statistics.fmean(filtered_returns) - statistics.fmean(unfiltered_returns),
                    "market_mean": statistics.fmean(all_market),
                    "filtered_p10": quantile(filtered_returns, 0.1),
                    "filtered_hit_ratio": sum(value > 0 for value in filtered_returns) / len(filtered_returns),
                })

    summary_fields = [
        "hypothesis_id", "predictor", "horizon", "valid_dates", "valid_pairs",
        "mean_cross_section_count", "mean_daily_rank_ic", "median_daily_rank_ic",
        "positive_ic_date_ratio", "mean_daily_market_return", "mean_daily_top_group_return",
        "mean_daily_bottom_group_return", "mean_daily_top_bottom_spread", "mean_daily_top_excess",
        "mean_daily_top_hit_ratio", "p10_daily_spread", "p90_daily_spread",
    ]
    summary_rows = []
    for (hypothesis, predictor, horizon), results in sorted(daily_results.items()):
        stats = aggregate_daily(results)
        if not stats:
            continue
        summary_rows.append([hypothesis, predictor, horizon, *[stats.get(field) for field in summary_fields[3:]]])

    state_fields = ["market_state", "horizon", "valid_dates", "valid_pairs", "mean_momentum_top_return", "mean_market_return", "mean_top_excess"]
    state_rows = []
    for (state, horizon), results in sorted(state_results.items()):
        state_rows.append([
            state, horizon, len(results), sum(item["count"] for item in results),
            statistics.fmean(item["top_mean"] for item in results),
            statistics.fmean(item["market_mean"] for item in results),
            statistics.fmean(item["top_excess"] for item in results),
        ])

    risk_fields = ["risk_filter", "horizon", "valid_dates", "valid_pairs", "mean_filtered_count", "mean_filtered_return", "mean_unfiltered_momentum_return", "mean_filter_return_delta", "mean_market_return", "mean_filtered_p10", "mean_filtered_hit_ratio"]
    risk_rows = []
    for (predictor, horizon), results in sorted(risk_results.items()):
        risk_rows.append([
            predictor, horizon, len(results), sum(item["count"] for item in results),
            statistics.fmean(item["filtered_count"] for item in results),
            statistics.fmean(item["filtered_mean"] for item in results),
            statistics.fmean(item["unfiltered_mean"] for item in results),
            statistics.fmean(item["filter_delta"] for item in results),
            statistics.fmean(item["market_mean"] for item in results),
            statistics.fmean(item["filtered_p10"] for item in results),
            statistics.fmean(item["filtered_hit_ratio"] for item in results),
        ])

    universe = {
        "etf_count": len(etfs),
        "membership_mode": "current_filtered_universe_not_point_in_time",
    }
    definitions = {
        "version": 1,
        "status": "exploratory_not_validated",
        "signal_timestamp": "Date-T features are available after close T; earliest reference execution is next available ETF observation open.",
        "forward_return": "close[i+h] / open[i+1] - 1; h is the 1/5/20/60-th subsequent ETF observation.",
        "horizons": list(HORIZONS),
        "hypothesis_ids": [f"H{i:02d}" for i in range(1, 8)],
        "date_start": market_dates[0] if market_dates else None,
        "date_end": market_dates[-1] if market_dates else None,
        "market_date_count": len(market_dates),
        "minimum_cross_section_pairs": MIN_PAIRS,
        "top_bottom_group_fraction": TOP_FRACTION,
        "risk_filter_fraction_within_momentum_top_group": RISK_FILTER_FRACTION,
        "valuation_predictors_lag_observations": 1,
        "aggregation": "Daily cross-sectional metrics are averaged across dates; each valid date receives equal weight.",
        "universe": universe,
        "limitations": [
            "Current filtered ETF universe only; historical membership is not point-in-time.",
            "No transaction costs, slippage, fill constraints or portfolio constraints are modeled.",
            "Valuation predictor timestamps are unknown; valuation predictors are lagged by one ETF observation.",
            "Results are exploratory associations, not validated strategies or causal claims.",
        ],
    }
    OUTPUT.mkdir(parents=True, exist_ok=True)
    write_compact(OUTPUT / "summary.json", "signal_summary", summary_fields, summary_rows, universe=universe)
    write_compact(OUTPUT / "market_states.json", "market_state_signal_summary", state_fields, state_rows, universe=universe)
    write_compact(OUTPUT / "risk_filters.json", "risk_filter_summary", risk_fields, risk_rows, universe=universe)
    (OUTPUT / "definitions.json").write_text(json.dumps(definitions, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return {
        "etfs": len(etfs),
        "market_dates": len(market_dates),
        "signal_summaries": len(summary_rows),
        "state_summaries": len(state_rows),
        "risk_filter_summaries": len(risk_rows),
    }


def write_compact(path: Path, dataset: str, fields: list[str], rows: list[list[Any]], **metadata: Any) -> None:
    payload = {"schema_version": 1, "dataset": dataset, **metadata, "fields": fields, "data": rows}
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(payload, ensure_ascii=False, separators=(",", ":"), allow_nan=False) + "\n", encoding="utf-8")
    tmp.replace(path)


if __name__ == "__main__":
    try:
        print(json.dumps({"status": "success", **build()}, ensure_ascii=False))
    except Exception as exc:
        print(f"Signal research build failed: {exc}", file=sys.stderr)
        raise SystemExit(1)
