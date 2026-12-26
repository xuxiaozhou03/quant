#!/usr/bin/env python3
"""Independently audit every saved ETF cross-sectional rank against source values."""
from __future__ import annotations

import json
import math
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ETF_DIR = ROOT / "data/features/etf"
LIST_FILE = ROOT / "data/etf/list.json"
REPORT = ROOT / "output/rank-audit-report.json"

SPECS = {
    **{f"return_{n}d": True for n in (1, 5, 20, 60, 120, 250)},
    **{f"volatility_{n}d": False for n in (20, 60, 250)},
    **{f"max_drawdown_{n}d": True for n in (20, 60, 250)},
    "amount_ma_20d": True,
    "amount_ma_60d": True,
    "pe_percentile": False,
    "pb_percentile": False,
    "ps_percentile": False,
}


def finite(value):
    return value if isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value) else None


def main():
    universe = json.loads(LIST_FILE.read_text(encoding="utf-8"))
    codes = [row[0] for row in universe["data"]]
    files = sorted(ETF_DIR.glob("*.json"))
    errors = []
    if len(codes) != len(set(codes)):
        errors.append("ETF list contains duplicate codes")
    file_codes = {p.stem for p in files}
    if file_codes != set(codes):
        errors.append(f"ETF file universe mismatch: missing={sorted(set(codes)-file_codes)[:10]}, extra={sorted(file_codes-set(codes))[:10]}")

    by_date = defaultdict(list)
    row_count = 0
    per_etf_dates = {}
    for path in files:
        payload = json.loads(path.read_text(encoding="utf-8"))
        code = path.stem
        if payload.get("code") != code:
            errors.append(f"{path.name}: code identity mismatch")
        fields = payload.get("fields", [])
        if len(fields) != len(set(fields)) or "date" not in fields:
            errors.append(f"{path.name}: invalid fields")
            continue
        ix = {name: i for i, name in enumerate(fields)}
        expected_rank_fields = {f"{name}_rank" for name in SPECS}
        if not expected_rank_fields.issubset(ix):
            errors.append(f"{path.name}: missing rank fields {sorted(expected_rank_fields-set(ix))}")
            continue
        dates = []
        previous = None
        for row in payload.get("data", []):
            if len(row) != len(fields):
                errors.append(f"{path.name}: row length mismatch")
                continue
            day = row[ix["date"]]
            if not isinstance(day, str) or (previous is not None and day <= previous):
                errors.append(f"{path.name}: dates not strictly increasing at {day}")
            previous = day
            dates.append(day)
            record = {"code": code, "row": row, "ix": ix}
            by_date[day].append(record)
            row_count += 1
        per_etf_dates[code] = dates

    metric_stats = {
        f"{name}_rank": {"participants": 0, "nulls": 0, "mismatches": 0, "tie_groups": 0, "dates_with_values": 0}
        for name in SPECS
    }
    mismatch_samples = []
    date_coverage = []
    for day in sorted(by_date):
        day_rows = by_date[day]
        date_coverage.append(len(day_rows))
        for feature, descending in SPECS.items():
            rank_field = f"{feature}_rank"
            valid = []
            for item in day_rows:
                value = finite(item["row"][item["ix"].get(feature, -1)]) if feature in item["ix"] else None
                if value is not None:
                    value = round(value, 8)
                stored = item["row"][item["ix"][rank_field]]
                if value is None:
                    metric_stats[rank_field]["nulls"] += 1
                    if stored is not None:
                        metric_stats[rank_field]["mismatches"] += 1
                        if len(mismatch_samples) < 30:
                            mismatch_samples.append({"date": day, "code": item["code"], "rank": rank_field, "value": None, "stored": stored, "expected": None})
                else:
                    valid.append((value, item, stored))
            if not valid:
                continue
            stat = metric_stats[rank_field]
            stat["dates_with_values"] += 1
            stat["participants"] += len(valid)
            valid.sort(key=lambda x: x[0], reverse=descending)
            previous_value = object()
            expected_rank = 0
            tie_sizes = defaultdict(int)
            for position, (value, item, stored) in enumerate(valid, 1):
                if position == 1 or value != previous_value:
                    expected_rank = position
                tie_sizes[expected_rank] += 1
                if stored != expected_rank:
                    stat["mismatches"] += 1
                    if len(mismatch_samples) < 30:
                        mismatch_samples.append({
                            "date": day, "code": item["code"], "rank": rank_field,
                            "value": value, "stored": stored, "expected": expected_rank,
                        })
                previous_value = value
            stat["tie_groups"] += sum(1 for size in tie_sizes.values() if size > 1)

    coverage = {
        "dates": len(date_coverage),
        "min_etfs_per_date": min(date_coverage) if date_coverage else 0,
        "max_etfs_per_date": max(date_coverage) if date_coverage else 0,
        "latest_date": max(by_date) if by_date else None,
        "latest_etfs": date_coverage[-1] if date_coverage else 0,
        "latest_date_valid_values": {},
    }
    if coverage["latest_date"]:
        latest_rows = by_date[coverage["latest_date"]]
        for feature in SPECS:
            coverage["latest_date_valid_values"][feature] = sum(
                finite(item["row"][item["ix"][feature]]) is not None
                for item in latest_rows if feature in item["ix"]
            )

    total_mismatches = sum(x["mismatches"] for x in metric_stats.values())
    report = {
        "status": "passed" if not errors and total_mismatches == 0 else "failed",
        "universe_etfs": len(codes),
        "feature_files": len(files),
        "feature_rows": row_count,
        "errors": errors[:100],
        "coverage": coverage,
        "metrics": metric_stats,
        "total_rank_mismatches": total_mismatches,
        "mismatch_samples": mismatch_samples,
        "ranking_rule": "independent competition rank; exact value ties share rank; following rank is skipped; null/non-finite values excluded",
        "universe_scope": "current filtered ETF list; not all listed ETFs and not point-in-time historical membership",
    }
    REPORT.parent.mkdir(parents=True, exist_ok=True)
    REPORT.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({
        "status": report["status"], "universe_etfs": len(codes), "feature_files": len(files),
        "feature_rows": row_count, "dates": coverage["dates"], "latest_date": coverage["latest_date"],
        "latest_etfs": coverage["latest_etfs"], "total_rank_mismatches": total_mismatches,
        "errors": len(errors), "report": str(REPORT),
    }, ensure_ascii=False))
    if report["status"] != "passed":
        raise SystemExit(1)


if __name__ == "__main__":
    main()
