#!/usr/bin/env python3
"""Build date-keyed ETF/index features and full-universe cross-sectional ranks."""
from __future__ import annotations

import argparse
import json
import math
import os
import shutil
import statistics
import sys
from collections import defaultdict, deque
from pathlib import Path
from typing import Any

DATA = Path("data")
FEATURES = DATA / "features"
RETURN_WINDOWS = (1, 5, 10, 20, 60, 120, 250)
RISK_WINDOWS = (20, 60, 120, 250)
RANK_WINDOWS = (1, 5, 20, 60, 120, 250)
FIELDS = [
    "date",
    *[f"return_{n}d" for n in RETURN_WINDOWS],
    *[f"price_high_{n}d" for n in (20, 60, 250)],
    *[f"price_low_{n}d" for n in (20, 60, 250)],
    *[f"price_position_{n}d" for n in (20, 60, 250)],
    *[f"distance_from_high_{n}d" for n in (20, 60, 250)],
    *[f"distance_from_low_{n}d" for n in (20, 60, 250)],
    *[f"volatility_{n}d" for n in RISK_WINDOWS],
    "downside_volatility_20d", "downside_volatility_60d",
    *[f"max_drawdown_{n}d" for n in RISK_WINDOWS],
    "daily_amplitude", "gap_pct",
    *[f"amount_ma_{n}d" for n in (5, 20, 60)],
    *[f"amount_median_{n}d" for n in (5, 20, 60)],
    *[f"volume_ma_{n}d" for n in (20, 60)],
    "amount_ratio_20d_60d", "zero_volume_days_20d",
    "pe_value", "pe_percentile", "pe_change_20d", "pe_zscore",
    "pb_value", "pb_percentile", "pb_change_20d", "pb_zscore",
    "ps_value", "ps_percentile", "ps_change_20d", "ps_zscore",
    *[f"excess_return_{n}d" for n in (1, 5, 20, 60, 120, 250)],
    *[f"tracking_error_{n}d" for n in (20, 60, 250)],
    *[f"correlation_{n}d" for n in (20, 60, 250)],
    "beta_60d", "beta_250d",
    *[f"return_{n}d_rank" for n in RANK_WINDOWS],
    *[f"volatility_{n}d_rank" for n in (20, 60, 250)],
    *[f"max_drawdown_{n}d_rank" for n in (20, 60, 250)],
    "amount_ma_20d_rank", "amount_ma_60d_rank",
    "pe_percentile_rank", "pb_percentile_rank", "ps_percentile_rank",
    *[f"excess_return_{n}d_rank" for n in (20, 60, 250)],
    *[f"tracking_error_{n}d_rank" for n in (20, 60, 250)],
]


def read_json(path: Path) -> Any:
    with path.open("r", encoding="utf-8") as f:
        return json.load(f)


def rows_from_compact(obj: dict[str, Any]) -> list[dict[str, Any]]:
    fields = obj.get("fields")
    rows = obj.get("data")
    if not isinstance(fields, list) or not isinstance(rows, list):
        raise ValueError("compact dataset must contain fields and data arrays")
    result = []
    for row in rows:
        if not isinstance(row, list) or len(row) != len(fields):
            raise ValueError("compact dataset row width does not match fields")
        result.append(dict(zip(fields, row)))
    return result


def finite(value: Any) -> float | None:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    value = float(value)
    return value if math.isfinite(value) else None


def mean(values: list[float]) -> float | None:
    return statistics.fmean(values) if values else None


def std(values: list[float]) -> float | None:
    return statistics.stdev(values) if len(values) >= 2 else None


def safe_ratio(a: float | None, b: float | None) -> float | None:
    return a / b if a is not None and b not in (None, 0) else None


def rolling_max_drawdown(closes: list[float]) -> float | None:
    peak = None
    worst = 0.0
    valid = False
    for value in closes:
        if value is None or value <= 0:
            continue
        valid = True
        peak = value if peak is None else max(peak, value)
        worst = min(worst, value / peak - 1.0)
    return worst if valid else None


def update_zscore(value: float | None, state: list[float], min_obs: int = 60) -> float | None:
    if value is None:
        return None
    count, average, m2 = state
    count += 1
    delta = value - average
    average += delta / count
    m2 += delta * (value - average)
    state[:] = [count, average, m2]
    if count < min_obs:
        return None
    deviation = math.sqrt(m2 / (count - 1))
    return (value - average) / deviation if deviation else None


def valuation_map(index_code: str) -> dict[str, dict[str, dict[str, float | None]]]:
    by_date: dict[str, dict[str, dict[str, float | None]]] = defaultdict(dict)
    for kind in ("PE", "PB", "PS"):
        path = DATA / "valuation" / index_code / f"{kind}.json"
        if not path.exists():
            continue
        obj = read_json(path)
        for row in rows_from_compact(obj):
            day = row.get("date")
            if not day:
                continue
            by_date[day][kind] = {
                "value": finite(row.get("value")),
                "percentile": finite(row.get("historical_percentile")),
            }
    return by_date


def calculate_etf(code: str, index_code: str, kline_obj: dict[str, Any]) -> list[dict[str, Any]]:
    source = rows_from_compact(kline_obj)
    source.sort(key=lambda r: r["date"])
    dates = [r["date"] for r in source]
    closes = [finite(r.get("close")) for r in source]
    highs = [finite(r.get("high")) for r in source]
    lows = [finite(r.get("low")) for r in source]
    opens = [finite(r.get("open")) for r in source]
    volumes = [finite(r.get("volume")) for r in source]
    amounts = [finite(r.get("amount")) for r in source]
    returns: list[float | None] = [None]
    for i in range(1, len(source)):
        returns.append(safe_ratio(closes[i], closes[i - 1]) - 1 if closes[i] is not None and closes[i - 1] not in (None, 0) else None)

    vals = valuation_map(index_code)
    val_history: dict[str, deque[float]] = {k: deque(maxlen=20) for k in ("PE", "PB", "PS")}
    val_stats: dict[str, list[float]] = {k: [0.0, 0.0, 0.0] for k in ("PE", "PB", "PS")}
    out: list[dict[str, Any]] = []
    for i, day in enumerate(dates):
        item: dict[str, Any] = {"date": day}
        for n in RETURN_WINDOWS:
            item[f"return_{n}d"] = (closes[i] / closes[i - n] - 1) if i >= n and closes[i] is not None and closes[i - n] not in (None, 0) else None

        for n in (20, 60, 250):
            start = max(0, i - n + 1)
            h = [x for x in highs[start:i + 1] if x is not None]
            l = [x for x in lows[start:i + 1] if x is not None]
            complete = i + 1 >= n and len(h) == n and len(l) == n
            hi, lo = (max(h) if complete else None), (min(l) if complete else None)
            item[f"price_high_{n}d"] = hi
            item[f"price_low_{n}d"] = lo
            item[f"price_position_{n}d"] = ((closes[i] - lo) / (hi - lo)) if closes[i] is not None and hi is not None and lo is not None and hi != lo else None
            item[f"distance_from_high_{n}d"] = (closes[i] / hi - 1) if closes[i] is not None and hi not in (None, 0) else None
            item[f"distance_from_low_{n}d"] = (closes[i] / lo - 1) if closes[i] is not None and lo not in (None, 0) else None

        for n in RISK_WINDOWS:
            window_returns = [x for x in returns[max(1, i - n + 1):i + 1] if x is not None]
            vol = std(window_returns)
            item[f"volatility_{n}d"] = vol * math.sqrt(252) if vol is not None and len(window_returns) == n else None
            window_closes = closes[max(0, i - n + 1):i + 1]
            item[f"max_drawdown_{n}d"] = rolling_max_drawdown(window_closes) if len(window_closes) == n and all(x is not None for x in window_closes) else None
        for n in (20, 60):
            neg = [x for x in returns[max(1, i - n + 1):i + 1] if x is not None and x < 0]
            dvol = std(neg)
            item[f"downside_volatility_{n}d"] = dvol * math.sqrt(252) if dvol is not None and len(neg) >= 2 and i >= n else None

        previous = closes[i - 1] if i > 0 else None
        item["daily_amplitude"] = (highs[i] - lows[i]) / previous if highs[i] is not None and lows[i] is not None and previous not in (None, 0) else None
        item["gap_pct"] = opens[i] / previous - 1 if opens[i] is not None and previous not in (None, 0) else None

        for n in (5, 20, 60):
            aw = [x for x in amounts[max(0, i - n + 1):i + 1] if x is not None]
            item[f"amount_ma_{n}d"] = mean(aw) if len(aw) == n else None
            item[f"amount_median_{n}d"] = statistics.median(aw) if len(aw) == n else None
        for n in (20, 60):
            vw = [x for x in volumes[max(0, i - n + 1):i + 1] if x is not None]
            item[f"volume_ma_{n}d"] = mean(vw) if len(vw) == n else None
        item["amount_ratio_20d_60d"] = safe_ratio(item["amount_ma_20d"], item["amount_ma_60d"])
        v20 = volumes[max(0, i - 19):i + 1]
        item["zero_volume_days_20d"] = sum(x == 0 for x in v20) if len(v20) == 20 and all(x is not None for x in v20) else None

        today_vals = vals.get(day, {})
        for kind, lower in (("PE", "pe"), ("PB", "pb"), ("PS", "ps")):
            current = today_vals.get(kind, {})
            value, percentile = current.get("value"), current.get("percentile")
            history = val_history[kind]
            prior_20th = history[0] if len(history) == 20 else None
            item[f"{lower}_value"] = value
            item[f"{lower}_percentile"] = percentile
            item[f"{lower}_change_20d"] = (value / prior_20th - 1) if value is not None and prior_20th not in (None, 0) else None
            item[f"{lower}_zscore"] = update_zscore(value, val_stats[kind])
            if value is not None:
                history.append(value)

        # The current raw repository has no index daily K-line series. Keep
        # ETF-vs-index return/tracking fields null until such source data exists.
        for n in (1, 5, 20, 60, 120, 250):
            item[f"excess_return_{n}d"] = None
        for n in (20, 60, 250):
            item[f"tracking_error_{n}d"] = None
            item[f"correlation_{n}d"] = None
        item["beta_60d"] = None
        item["beta_250d"] = None
        out.append(item)
    return out


def competition_ranks(records: dict[str, list[dict[str, Any]]]) -> None:
    specs: dict[str, bool] = {}
    for n in RANK_WINDOWS:
        specs[f"return_{n}d"] = True
    for n in (20, 60, 250):
        specs[f"volatility_{n}d"] = False
        specs[f"max_drawdown_{n}d"] = True
    for n in (20, 60):
        specs[f"amount_ma_{n}d"] = True
    for name in ("pe_percentile", "pb_percentile", "ps_percentile"):
        specs[name] = False
    for n in (20, 60, 250):
        specs[f"excess_return_{n}d"] = True
        specs[f"tracking_error_{n}d"] = False

    by_date: dict[str, list[tuple[str, dict[str, Any]]]] = defaultdict(list)
    for code, rows in records.items():
        for row in rows:
            by_date[row["date"]].append((code, row))

    for day_rows in by_date.values():
        for feature, descending in specs.items():
            valid = [(code, row, finite(row.get(feature))) for code, row in day_rows]
            valid = [(code, row, value) for code, row, value in valid if value is not None]
            valid.sort(key=lambda x: x[2], reverse=descending)
            previous_value = object()
            rank = 0
            for position, (_, row, value) in enumerate(valid, 1):
                if position == 1 or value != previous_value:
                    rank = position
                row[f"{feature}_rank"] = rank
                previous_value = value
        # Every rank field exists, including null for non-participants.
        for _, row in day_rows:
            for feature in specs:
                row.setdefault(f"{feature}_rank", None)


def write_compact(path: Path, identity: dict[str, Any], fields: list[str], rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = {**identity, "fields": fields, "data": [[row.get(k) for k in fields] for row in rows]}
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(payload, ensure_ascii=False, separators=(",", ":"), allow_nan=False) + "\n", encoding="utf-8")
    tmp.replace(path)


def load_etf_list() -> list[dict[str, Any]]:
    obj = read_json(DATA / "etf" / "list.json")
    return rows_from_compact(obj)


def build(force: bool = False) -> dict[str, int]:
    etfs = load_etf_list()
    records: dict[str, list[dict[str, Any]]] = {}
    index_codes: set[str] = set()
    for etf in etfs:
        code, index_code = etf.get("code"), etf.get("index_code")
        if not code or not index_code:
            raise ValueError(f"ETF list row missing code/index_code: {etf}")
        source = DATA / "klines" / f"{code}.json"
        if not source.exists():
            raise FileNotFoundError(f"Missing K-line file: {source}")
        records[code] = calculate_etf(code, index_code, read_json(source))
        index_codes.add(index_code)

    competition_ranks(records)

    stage = DATA / ".features-build-tmp"
    if stage.exists():
        shutil.rmtree(stage)
    stage.mkdir(parents=True)
    for etf in etfs:
        code = etf["code"]
        rows = records[code]
        write_compact(stage / "etf" / f"{code}.json", {"code": code, "index_code": etf["index_code"]}, FIELDS, rows)

    # Index features currently contain valuation histories only. Index price
    # features are intentionally omitted because raw index K-lines are absent.
    index_count = 0
    for index_code in sorted(index_codes):
        vmap = valuation_map(index_code)
        days = sorted(vmap)
        rows = []
        history: dict[str, deque[float]] = {k: deque(maxlen=20) for k in ("PE", "PB", "PS")}
        stats: dict[str, list[float]] = {k: [0.0, 0.0, 0.0] for k in ("PE", "PB", "PS")}
        for day in days:
            row: dict[str, Any] = {"date": day}
            for kind, lower in (("PE", "pe"), ("PB", "pb"), ("PS", "ps")):
                item = vmap[day].get(kind, {})
                value, percentile = item.get("value"), item.get("percentile")
                prior_20th = history[kind][0] if len(history[kind]) == 20 else None
                row[f"{lower}_value"] = value
                row[f"{lower}_percentile"] = percentile
                row[f"{lower}_change_20d"] = value / prior_20th - 1 if value is not None and prior_20th not in (None, 0) else None
                row[f"{lower}_zscore"] = update_zscore(value, stats[kind])
                if value is not None:
                    history[kind].append(value)
            rows.append(row)
        index_fields = ["date"] + [f"{p}_{suffix}" for p in ("pe", "pb", "ps") for suffix in ("value", "percentile", "change_20d", "zscore")]
        write_compact(stage / "index" / f"{index_code}.json", {"index_code": index_code}, index_fields, rows)
        index_count += 1

    definitions = {
        "version": 1,
        "date_dimension": "All feature records are keyed by trading date.",
        "longitudinal": "Compare one instrument across dates.",
        "cross_sectional": "Compare ETFs on the same date across the full currently tracked ETF universe.",
        "ranking": "Competition rank; ties share rank and next rank is skipped; missing values are excluded.",
        "windows": {"returns": list(RETURN_WINDOWS), "risk": list(RISK_WINDOWS)},
        "annualization": "252 trading days",
        "limitations": [
            "The current ETF list is a current snapshot; historical ranks use today's tracked universe and are not guaranteed point-in-time universe ranks.",
            "Historical scale and premium rate are unavailable and are not backfilled.",
            "Index daily K-lines are not present, so ETF-index excess return, tracking error, correlation and beta remain null.",
            "No premium rate or turnover rate is inferred without source data."
        ],
        "technical_indicators": "MA/EMA/MACD/RSI/KDJ/Bollinger/ATR and parameterized indicators are calculated on demand, not persisted."
    }
    metadata_path = stage / "metadata" / "feature_definitions.json"
    metadata_path.parent.mkdir(parents=True, exist_ok=True)
    metadata_path.write_text(json.dumps(definitions, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    # Promote only after every ETF, index and metadata file has been generated.
    for group in ("etf", "index", "metadata"):
        source_dir = stage / group
        target_dir = FEATURES / group
        target_dir.mkdir(parents=True, exist_ok=True)
        staged_names = set()
        for source_file in sorted(source_dir.glob("*.json")):
            staged_names.add(source_file.name)
            os.replace(source_file, target_dir / source_file.name)
        for stale in target_dir.glob("*.json"):
            if stale.name not in staged_names:
                stale.unlink()
    shutil.rmtree(stage, ignore_errors=True)
    return {"etfs": len(records), "indexes": index_count, "etf_feature_rows": sum(len(v) for v in records.values())}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--force", action="store_true", help="Rebuild all feature histories (default also rebuilds for correctness).")
    args = parser.parse_args()
    try:
        result = build(force=args.force)
        print(json.dumps({"status": "success", **result}, ensure_ascii=False))
        return 0
    except Exception as exc:
        print(f"Feature build failed: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
