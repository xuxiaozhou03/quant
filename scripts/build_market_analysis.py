#!/usr/bin/env python3
"""Build date-aligned market statistics and the latest ETF cross-sectional panel."""
from __future__ import annotations

import json
import math
import statistics
import sys
from datetime import date
from pathlib import Path
from typing import Any

DATA = Path("data")
FEATURES = DATA / "features"
OUTPUT = DATA / "analysis"
RETURN_WINDOWS = (1, 5, 20, 60)
VOL_WINDOWS = (20, 60)
DRAWDOWN_WINDOWS = (20, 60)
AMOUNT_WINDOWS = (20, 60)
CONFIG_PATH = Path("config/market_analysis.json")
CONFIG = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
MIN_TREND_SAMPLE = int(CONFIG["trend"]["minimum_valid_etfs"])
RISK_LOOKBACK = int(CONFIG["risk"]["lookback_market_dates"])
MIN_RISK_HISTORY = int(CONFIG["risk"]["minimum_valid_history"])
STRONG_RETURN_THRESHOLD = float(CONFIG["trend"]["strong_median_return_20d_gt"])
WEAK_RETURN_THRESHOLD = float(CONFIG["trend"]["weak_median_return_20d_lt"])
STRONG_BREADTH = float(CONFIG["trend"]["strong_advancing_ratio_gte"])
WEAK_BREADTH = float(CONFIG["trend"]["weak_advancing_ratio_lte"])
RISK_HIGH_PERCENTILE = float(CONFIG["risk"]["high_percentile_gte"])
RISK_LOW_PERCENTILE = float(CONFIG["risk"]["low_percentile_lte"])
MIN_CORRELATION_PAIRS = int(CONFIG["correlation"]["minimum_pairs"])
RANK_CHANGE_LOOKBACK = int(CONFIG["strength"]["rank_change_lookback_observations"])
PERSISTENCE_LOOKBACK = int(CONFIG["strength"]["top_quintile_persistence_market_dates"])
TOP_QUINTILE_FRACTION = float(CONFIG["strength"]["top_quintile_fraction"])


def read_json(path: Path) -> Any:
    with path.open("r", encoding="utf-8") as handle:
        return json.load(handle)


def rows_from_compact(obj: dict[str, Any]) -> list[dict[str, Any]]:
    fields, data = obj.get("fields"), obj.get("data")
    if not isinstance(fields, list) or not isinstance(data, list):
        raise ValueError("compact dataset must contain fields and data arrays")
    rows: list[dict[str, Any]] = []
    for index, row in enumerate(data):
        if not isinstance(row, list) or len(row) != len(fields):
            raise ValueError(f"compact row {index} width does not match fields")
        rows.append(dict(zip(fields, row)))
    return rows


def finite(value: Any) -> float | None:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    number = float(value)
    return number if math.isfinite(number) else None


def quantile(values: list[float], probability: float) -> float | None:
    if not values:
        return None
    ordered = sorted(values)
    if len(ordered) == 1:
        return ordered[0]
    position = (len(ordered) - 1) * probability
    lower = math.floor(position)
    upper = math.ceil(position)
    if lower == upper:
        return ordered[lower]
    fraction = position - lower
    return ordered[lower] * (1 - fraction) + ordered[upper] * fraction


def distribution(values: list[float]) -> dict[str, float | None]:
    if not values:
        return {key: None for key in ("mean", "median", "p10", "p25", "p75", "p90", "min", "max")}
    return {
        "mean": statistics.fmean(values),
        "median": quantile(values, 0.5),
        "p10": quantile(values, 0.1),
        "p25": quantile(values, 0.25),
        "p75": quantile(values, 0.75),
        "p90": quantile(values, 0.9),
        "min": min(values),
        "max": max(values),
    }


def correlation(pairs: list[tuple[float, float]]) -> float | None:
    if len(pairs) < MIN_CORRELATION_PAIRS:
        return None
    left = [pair[0] for pair in pairs]
    right = [pair[1] for pair in pairs]
    mean_left = statistics.fmean(left)
    mean_right = statistics.fmean(right)
    covariance = sum((x - mean_left) * (y - mean_right) for x, y in pairs)
    variance_left = sum((x - mean_left) ** 2 for x in left)
    variance_right = sum((y - mean_right) ** 2 for y in right)
    denominator = math.sqrt(variance_left * variance_right)
    return covariance / denominator if denominator else None


def breadth(values: list[float]) -> dict[str, int | float | None]:
    valid = len(values)
    advancing = sum(value > 0 for value in values)
    declining = sum(value < 0 for value in values)
    unchanged = sum(value == 0 for value in values)
    return {
        "count": valid,
        "advancers": advancing,
        "decliners": declining,
        "unchanged": unchanged,
        "advancing_ratio": advancing / valid if valid else None,
        "declining_ratio": declining / valid if valid else None,
        "unchanged_ratio": unchanged / valid if valid else None,
    }


def daily_cross_sections(
    feature_sets: dict[str, list[dict[str, Any]]],
) -> dict[str, list[dict[str, Any]]]:
    by_date: dict[str, list[dict[str, Any]]] = {}
    for code, rows in feature_sets.items():
        for row in rows:
            day = row.get("date")
            if not isinstance(day, str):
                raise ValueError(f"{code}: feature row missing date")
            by_date.setdefault(day, []).append({"code": code, **row})
    return {day: by_date[day] for day in sorted(by_date)}


def market_daily_rows(
    feature_sets: dict[str, list[dict[str, Any]]],
) -> tuple[list[str], list[list[Any]]]:
    cross_sections = daily_cross_sections(feature_sets)
    fields = ["date", "etf_count"]
    for window in RETURN_WINDOWS:
        prefix = f"return_{window}d"
        fields.extend([
            f"{prefix}_count", f"{prefix}_advancers", f"{prefix}_decliners",
            f"{prefix}_unchanged", f"{prefix}_advancing_ratio",
            f"{prefix}_declining_ratio", f"{prefix}_unchanged_ratio",
            f"{prefix}_mean", f"{prefix}_median", f"{prefix}_p10",
            f"{prefix}_p25", f"{prefix}_p75", f"{prefix}_p90",
            f"{prefix}_min", f"{prefix}_max",
        ])
    for prefix in (
        "volatility_20d", "volatility_60d",
        "max_drawdown_20d", "max_drawdown_60d",
        "amount_ma_20d", "amount_ma_60d",
    ):
        fields.extend([f"{prefix}_count", f"{prefix}_median", f"{prefix}_p75", f"{prefix}_p90"])
    fields.extend([
        "amount_ma_20d_total", "return_20d_volatility_20d_pair_count",
        "return_20d_volatility_20d_correlation", "trend_state", "risk_state", "market_state",
        "trend_sample_count", "risk_sample_count", "risk_history_valid_count", "volatility_20d_median_percentile",
        "trend_reason", "risk_reason",
    ])

    rows: list[dict[str, Any]] = []
    for day, cross in cross_sections.items():
        row: dict[str, Any] = {"date": day, "etf_count": len(cross)}
        for window in RETURN_WINDOWS:
            prefix = f"return_{window}d"
            values = [v for item in cross if (v := finite(item.get(prefix))) is not None]
            row.update({f"{prefix}_{k}": v for k, v in breadth(values).items()})
            row.update({f"{prefix}_{k}": v for k, v in distribution(values).items()})
        for prefix in (
            "volatility_20d", "volatility_60d",
            "max_drawdown_20d", "max_drawdown_60d",
            "amount_ma_20d", "amount_ma_60d",
        ):
            values = [v for item in cross if (v := finite(item.get(prefix))) is not None]
            row[f"{prefix}_count"] = len(values)
            row[f"{prefix}_median"] = quantile(values, 0.5)
            row[f"{prefix}_p75"] = quantile(values, 0.75)
            row[f"{prefix}_p90"] = quantile(values, 0.9)
        amount_values = [v for item in cross if (v := finite(item.get("amount_ma_20d"))) is not None]
        row["amount_ma_20d_total"] = sum(amount_values) if amount_values else None
        return_risk_pairs = [
            (ret, vol)
            for item in cross
            if (ret := finite(item.get("return_20d"))) is not None
            and (vol := finite(item.get("volatility_20d"))) is not None
        ]
        row["return_20d_volatility_20d_pair_count"] = len(return_risk_pairs)
        row["return_20d_volatility_20d_correlation"] = correlation(return_risk_pairs)

        trend_values = [v for item in cross if (v := finite(item.get("return_20d"))) is not None]
        trend_breadth = row.get("return_20d_advancing_ratio")
        trend_median = row.get("return_20d_median")
        if len(trend_values) < MIN_TREND_SAMPLE or trend_breadth is None or trend_median is None:
            row["trend_state"] = "insufficient"
            row["trend_reason"] = (
                f"有效20日收益样本 {len(trend_values)}，至少需要 {MIN_TREND_SAMPLE}；"
                "或趋势统计量缺失"
            )
        elif trend_median > STRONG_RETURN_THRESHOLD and trend_breadth >= STRONG_BREADTH:
            row["trend_state"] = "strong"
            row["trend_reason"] = (
                f"20日收益中位数 {trend_median:.6f} > 0，"
                f"上涨比例 {trend_breadth:.4f} >= {STRONG_BREADTH:.2f}"
            )
        elif trend_median < WEAK_RETURN_THRESHOLD and trend_breadth <= WEAK_BREADTH:
            row["trend_state"] = "weak"
            row["trend_reason"] = (
                f"20日收益中位数 {trend_median:.6f} < 0，"
                f"上涨比例 {trend_breadth:.4f} <= {WEAK_BREADTH:.2f}"
            )
        else:
            row["trend_state"] = "mixed"
            row["trend_reason"] = (
                f"20日收益中位数 {trend_median:.6f}，"
                f"上涨比例 {trend_breadth:.4f}，未同时满足偏强或偏弱条件"
            )
        row["trend_sample_count"] = len(trend_values)
        row["risk_sample_count"] = row["volatility_20d_count"]
        row["volatility_20d_median_percentile"] = None
        row["risk_state"] = "insufficient"
        row["risk_reason"] = "等待滚动历史波动率分位计算"
        row["market_state"] = "insufficient"
        rows.append(row)

    # Risk percentile is based on up to 252 available market dates, including today.
    history_values: list[float | None] = []
    for row in rows:
        current = finite(row.get("volatility_20d_median"))
        window = (history_values + [current])[-RISK_LOOKBACK:]
        valid_window = [value for value in window if value is not None]
        row["risk_history_valid_count"] = len(valid_window)
        if current is None:
            row["risk_state"] = "insufficient"
            row["risk_reason"] = "当日横截面20日波动率中位数缺失"
            row["market_state"] = "insufficient"
        elif len(valid_window) < MIN_RISK_HISTORY:
            row["risk_state"] = "insufficient"
            row["risk_reason"] = (
                f"过去最多{RISK_LOOKBACK}个市场日期中有效波动率样本 {len(valid_window)}，"
                f"至少需要 {MIN_RISK_HISTORY}"
            )
            row["volatility_20d_median_percentile"] = None
            row["market_state"] = "insufficient"
        else:
            percentile = sum(value <= current for value in valid_window) / len(valid_window) * 100
            row["volatility_20d_median_percentile"] = percentile
            if percentile >= RISK_HIGH_PERCENTILE:
                row["risk_state"] = "high"
            elif percentile <= RISK_LOW_PERCENTILE:
                row["risk_state"] = "low"
            else:
                row["risk_state"] = "normal"
            row["risk_reason"] = (
                f"横截面20日年化波动率中位数 {current:.6f}，"
                f"过去最多{RISK_LOOKBACK}个市场日期中有效样本经验分位 {percentile:.2f}%"
            )
            trend_state = row["trend_state"]
            if trend_state == "insufficient":
                row["market_state"] = "insufficient"
            else:
                row["market_state"] = f"{trend_state}_{row['risk_state']}_risk"
        history_values.append(current)

    return fields, [[row.get(field) for field in fields] for row in rows]


def latest_etf_panel(
    etfs: list[dict[str, Any]],
    feature_sets: dict[str, list[dict[str, Any]]],
) -> tuple[str, list[str], list[list[Any]]]:
    all_dates = [row["date"] for rows in feature_sets.values() for row in rows]
    if not all_dates:
        raise ValueError("no ETF feature dates available")
    latest_date = max(all_dates)
    metadata = {str(item["code"]): item for item in etfs}
    dates = sorted({row["date"] for rows in feature_sets.values() for row in rows})
    recent_dates = dates[-PERSISTENCE_LOOKBACK:]
    by_date: dict[str, list[dict[str, Any]]] = daily_cross_sections(feature_sets)
    valid_return20_count = {
        day: sum(finite(item.get("return_20d")) is not None for item in items)
        for day, items in by_date.items()
    }
    panel_fields = [
        "code", "name", "index_name", "index_code", "scale", "feature_date",
        "return_20d_rank_change_5d", "return_20d_momentum_change_5d",
        "return_20d_top_quintile_days_20d",
        *[f"return_{n}d" for n in (1, 5, 20, 60, 120, 250)],
        *[f"return_{n}d_rank" for n in (1, 5, 20, 60, 120, 250)],
        *[f"volatility_{n}d" for n in (20, 60, 250)],
        *[f"volatility_{n}d_rank" for n in (20, 60, 250)],
        "downside_volatility_20d", "downside_volatility_60d",
        *[f"max_drawdown_{n}d" for n in (20, 60, 250)],
        *[f"max_drawdown_{n}d_rank" for n in (20, 60, 250)],
        "amount_ma_20d", "amount_ma_20d_rank",
        *[f"{kind}_{suffix}" for kind in ("pe", "pb", "ps") for suffix in ("value", "percentile", "change_20d", "zscore", "percentile_rank")],
    ]
    output: list[list[Any]] = []
    for code in sorted(feature_sets):
        by_day = {row["date"]: row for row in feature_sets[code]}
        feature = by_day.get(latest_date)
        if feature is None:
            continue
        history = feature_sets[code]
        previous = history[-(RANK_CHANGE_LOOKBACK + 1)] if len(history) > RANK_CHANGE_LOOKBACK else None
        current_rank = finite(feature.get("return_20d_rank"))
        previous_rank = finite(previous.get("return_20d_rank")) if previous else None
        current_momentum = finite(feature.get("return_20d"))
        previous_momentum = finite(previous.get("return_20d")) if previous else None
        rank_change = previous_rank - current_rank if previous_rank is not None and current_rank is not None else None
        momentum_change = (
            current_momentum - previous_momentum
            if current_momentum is not None and previous_momentum is not None else None
        )
        top_quintile_days = 0
        recent_by_day = {item["date"]: item for item in history}
        for recent_day in recent_dates:
            recent_feature = recent_by_day.get(recent_day)
            sample_count = valid_return20_count.get(recent_day, 0)
            rank = finite(recent_feature.get("return_20d_rank")) if recent_feature else None
            if rank is not None and sample_count and rank <= math.ceil(sample_count * TOP_QUINTILE_FRACTION):
                top_quintile_days += 1
        meta = metadata[code]
        row = {
            "code": code,
            "name": meta.get("name"),
            "index_name": meta.get("index_name"),
            "index_code": meta.get("index_code"),
            "scale": finite(meta.get("scale")),
            "feature_date": latest_date,
            "return_20d_rank_change_5d": rank_change,
            "return_20d_momentum_change_5d": momentum_change,
            "return_20d_top_quintile_days_20d": top_quintile_days,
            **feature,
        }
        output.append([row.get(field) for field in panel_fields])
    return latest_date, panel_fields, output


def index_valuation_panel(
    etfs: list[dict[str, Any]],
    feature_sets: dict[str, list[dict[str, Any]]],
) -> tuple[list[str], list[list[Any]]]:
    fields = [
        "index_code", "index_name", "etf_code", "valuation_level", "feature_date",
        *[f"{kind}_{suffix}" for kind in ("pe", "pb", "ps") for suffix in ("value", "percentile", "change_20d", "zscore")],
        *[f"{kind}_{metric}_return_20d_pair_count" for kind in ("pe", "pb", "ps") for metric in ("percentile", "change_20d")],
        *[f"{kind}_{metric}_return_20d_correlation" for kind in ("pe", "pb", "ps") for metric in ("percentile", "change_20d")],
    ]
    output: list[list[Any]] = []
    for etf in etfs:
        code = str(etf["code"])
        index_code = str(etf["index_code"])
        path = FEATURES / "index" / f"{index_code}.json"
        if not path.is_file():
            continue
        index_rows = rows_from_compact(read_json(path))
        if not index_rows:
            continue
        etf_by_day = {row["date"]: row for row in feature_sets[code]}
        pairs_by_kind: dict[str, dict[str, list[tuple[float, float]]]] = {
            kind: {"percentile": [], "change_20d": []} for kind in ("pe", "pb", "ps")
        }
        for index_row in index_rows:
            etf_row = etf_by_day.get(index_row["date"])
            if etf_row is None:
                continue
            etf_return = finite(etf_row.get("return_20d"))
            if etf_return is None:
                continue
            for kind in ("pe", "pb", "ps"):
                for metric in ("percentile", "change_20d"):
                    value = finite(index_row.get(f"{kind}_{metric}"))
                    if value is not None:
                        pairs_by_kind[kind][metric].append((value, etf_return))
        latest = index_rows[-1]
        row: dict[str, Any] = {
            "index_code": index_code,
            "index_name": etf.get("index_name"),
            "etf_code": code,
            "valuation_level": "tracking_index",
            "feature_date": latest["date"],
            **latest,
        }
        for kind in ("pe", "pb", "ps"):
            for metric in ("percentile", "change_20d"):
                pairs = pairs_by_kind[kind][metric]
                row[f"{kind}_{metric}_return_20d_pair_count"] = len(pairs)
                row[f"{kind}_{metric}_return_20d_correlation"] = correlation(pairs)
        output.append([row.get(field) for field in fields])
    return fields, output


def load_inputs() -> tuple[list[dict[str, Any]], dict[str, list[dict[str, Any]]]]:
    etfs = rows_from_compact(read_json(DATA / "etf" / "list.json"))
    feature_sets: dict[str, list[dict[str, Any]]] = {}
    for etf in etfs:
        code = str(etf["code"])
        path = FEATURES / "etf" / f"{code}.json"
        if not path.is_file():
            raise FileNotFoundError(f"missing ETF feature file: {path}")
        feature_sets[code] = rows_from_compact(read_json(path))
    return etfs, feature_sets


def write_compact(path: Path, dataset: str, fields: list[str], rows: list[list[Any]], **metadata: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "schema_version": 1,
        "dataset": dataset,
        **metadata,
        "fields": fields,
        "data": rows,
    }
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(
        json.dumps(payload, ensure_ascii=False, separators=(",", ":"), allow_nan=False) + "\n",
        encoding="utf-8",
    )
    tmp.replace(path)


def build() -> dict[str, int | str]:
    etfs, feature_sets = load_inputs()
    market_fields, market_rows = market_daily_rows(feature_sets)
    latest_date, panel_fields, panel_rows = latest_etf_panel(etfs, feature_sets)
    index_fields, index_rows = index_valuation_panel(etfs, feature_sets)
    universe = {
        "name": "current_filtered_tracked_etf_universe",
        "etf_count": len(etfs),
        "membership_mode": "current_filtered_universe_not_point_in_time",
    }
    write_compact(
        OUTPUT / "market" / "daily.json", "market_daily",
        market_fields, market_rows, universe=universe,
    )
    write_compact(
        OUTPUT / "etf" / "latest.json", "etf_latest",
        panel_fields, panel_rows, feature_date=latest_date, universe=universe,
    )
    write_compact(
        OUTPUT / "index" / "valuation_latest.json", "index_valuation_latest",
        index_fields, index_rows, universe=universe,
    )
    definitions = {
        "version": 1,
        "feature_definition_version": 1,
        "configuration": CONFIG,
        "date_dimension": "Exact trading-date alignment; no forward fill.",
        "universe": universe,
        "coverage": {
            "etf_latest_panel_rows": len(panel_rows),
            "index_valuation_rows": len(index_rows),
            "tracked_etfs_without_index_valuation_history": len(etfs) - len(index_rows),
        },
        "missing_values": "Nulls are excluded from each metric's valid sample denominator.",
        "return_windows": list(RETURN_WINDOWS),
        "trend": {
            "minimum_valid_etfs": MIN_TREND_SAMPLE,
            "strong_median_return_20d_gt": STRONG_RETURN_THRESHOLD,
            "strong_advancing_ratio_gte": STRONG_BREADTH,
            "weak_median_return_20d_lt": WEAK_RETURN_THRESHOLD,
            "weak_advancing_ratio_lte": WEAK_BREADTH,
        },
        "strength": {
            "rank_change_5d": f"rank {RANK_CHANGE_LOOKBACK} ETF trading observations earlier minus current rank; positive means rank improved",
            "momentum_change_5d": f"current return_20d minus return_20d {RANK_CHANGE_LOOKBACK} ETF trading observations earlier",
            "top_quintile_persistence": f"count of the latest {PERSISTENCE_LOOKBACK} market dates where return_20d rank is in the top {TOP_QUINTILE_FRACTION:.0%} of valid ETFs",
        },
        "risk_return_relationship": {
            "metric": "same-date cross-sectional Pearson correlation between return_20d and volatility_20d",
            "minimum_pairs": MIN_CORRELATION_PAIRS,
            "interpretation": "descriptive association, not causation or forecast",
        },
        "valuation_return_relationship": {
            "metric": "tracking-index PE/PB/PS historical percentile and 20-day change versus its representative ETF return_20d",
            "alignment": "exact trading dates only; no forward fill",
            "minimum_pairs": MIN_CORRELATION_PAIRS,
            "interpretation": "historical correlation is descriptive, not causal or predictive",
        },
        "risk": {
            "metric": "cross-sectional median of annualized volatility_20d",
            "lookback_market_dates": RISK_LOOKBACK,
            "minimum_valid_history": MIN_RISK_HISTORY,
            "high_percentile_gte": RISK_HIGH_PERCENTILE,
            "low_percentile_lte": RISK_LOW_PERCENTILE,
            "percentile": "100 * count(window_value <= current_value) / window_count",
        },
        "limitations": [
            "Universe is the current filtered ETF list, not all listed ETFs.",
            "Historical membership is not point-in-time and may contain survivorship/membership bias.",
            "Scale is a current snapshot and is not historical.",
            "Index PE/PB/PS are tracking-index valuations, not ETF-specific valuations.",
            "No premium rate, turnover rate, ETF-index excess return, tracking error, correlation or beta is inferred.",
        ],
    }
    metadata_path = OUTPUT / "metadata" / "analysis_definitions.json"
    metadata_path.parent.mkdir(parents=True, exist_ok=True)
    tmp = metadata_path.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(definitions, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    tmp.replace(metadata_path)
    return {
        "etfs": len(etfs),
        "market_dates": len(market_rows),
        "latest_date": latest_date,
        "latest_panel_rows": len(panel_rows),
        "index_valuation_rows": len(index_rows),
    }


if __name__ == "__main__":
    try:
        print(json.dumps({"status": "success", **build()}, ensure_ascii=False))
    except Exception as exc:
        print(f"Market analysis build failed: {exc}", file=sys.stderr)
        raise SystemExit(1)
