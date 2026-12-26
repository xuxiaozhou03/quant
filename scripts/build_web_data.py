#!/usr/bin/env python3
"""Prepare the minimal static JSON data tree consumed by GitHub Pages."""
from __future__ import annotations

import argparse
import json
import os
import shutil
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "data"
WEB = ROOT / "web"
OUTPUT = WEB / "data"


def read_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def compact_copy(source: Path, relative: str) -> None:
    destination = OUTPUT / relative
    destination.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(source, destination)


def tree_copy(source: Path, relative: str) -> None:
    destination = OUTPUT / relative
    if destination.exists():
        shutil.rmtree(destination)
    shutil.copytree(source, destination)


def rows_by_fields(obj: dict[str, Any]) -> list[dict[str, Any]]:
    return [dict(zip(obj["fields"], row)) for row in obj.get("data", [])]


def build_manifest(commit_sha: str, base_path: str) -> dict[str, Any]:
    etf_list = read_json(OUTPUT / "etf" / "list.json")
    etf_latest = read_json(OUTPUT / "analysis" / "etf" / "latest.json")
    latest_by_code = {row["code"]: row for row in rows_by_fields(etf_latest)}
    etfs = []
    for etf in rows_by_fields(etf_list):
        code = etf["code"]
        index_code = etf.get("index_code")
        valuation_root = f"valuation/{index_code}" if index_code else None
        etfs.append({
            "code": code,
            "name": etf.get("name"),
            "scale": etf.get("scale"),
            "index_name": etf.get("index_name"),
            "index_code": index_code,
            "feature_date": latest_by_code.get(code, {}).get("feature_date"),
            "latest": latest_by_code.get(code),
            "feature_path": f"features/etf/{code}.json",
            "kline_path": f"klines/{code}.json",
            "valuation_paths": {
                kind: f"{valuation_root}/{kind}.json" if valuation_root and (OUTPUT / valuation_root / f"{kind}.json").is_file() else None
                for kind in ("PE", "PB", "PS")
            },
        })

    backtests = []
    backtest_root = OUTPUT / "backtests"
    if backtest_root.exists():
        for summary_path in sorted(backtest_root.glob("*/summary.json")):
            obj = read_json(summary_path)
            rows = rows_by_fields(obj)
            if not rows:
                continue
            row = rows[0]
            run_id = row.get("run_id") or summary_path.parent.name
            backtests.append({
                "run_id": run_id,
                "strategy_name": row.get("strategy_name"),
                "start_date": row.get("start_date"),
                "end_date": row.get("end_date"),
                "total_return": row.get("total_return"),
                "annualized_return": row.get("annualized_return"),
                "annualized_volatility": row.get("annualized_volatility"),
                "sharpe": row.get("sharpe"),
                "max_drawdown": row.get("max_drawdown"),
                "benchmark_total_return": row.get("benchmark_total_return"),
                "total_cost": row.get("total_cost"),
                "summary_path": f"backtests/{summary_path.parent.name}/summary.json",
                "daily_path": f"backtests/{summary_path.parent.name}/daily.json",
                "trades_path": f"backtests/{summary_path.parent.name}/trades.json",
                "holdings_path": f"backtests/{summary_path.parent.name}/holdings.json",
                "config_path": f"backtests/{summary_path.parent.name}/config.json",
            })

    status = read_json(OUTPUT / "status.json") if (OUTPUT / "status.json").is_file() else {}
    provenance_index_path = OUTPUT / "provenance" / "index.json"
    if (OUTPUT / "provenance").is_dir():
        provenance_items = []
        for provenance_path in sorted((OUTPUT / "provenance").glob("*.json")):
            if provenance_path.name == "index.json":
                continue
            provenance = read_json(provenance_path)
            provenance_items.append({
                "stage": provenance.get("stage", provenance_path.stem),
                "path": provenance_path.relative_to(OUTPUT).as_posix(),
                "source_commit": provenance.get("source_commit"),
                "generated_at": provenance.get("generated_at"),
                "workflow": provenance.get("workflow"),
            })
        provenance_index_path.write_text(
            json.dumps({"schema_version": 1, "stages": provenance_items}, ensure_ascii=False, separators=(",", ":")) + "\\n",
            encoding="utf-8",
        )
    feature_dates = [row.get("feature_date") for row in latest_by_code.values() if row.get("feature_date")]
    latest_feature_date = max(feature_dates) if feature_dates else None
    return {
        "schema_version": 1,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "data_version": commit_sha or "local",
        "base_path": base_path,
        "latest_feature_date": latest_feature_date,
        "universe": {
            "etf_count": len(etfs),
            "membership_mode": "current_filtered_universe_not_point_in_time",
            "description": "当前筛选 ETF 集合；不代表历史 point-in-time 成分。",
        },
        "status": status,
        "etfs": etfs,
        "backtests": backtests,
        "datasets": {
            "etf_list": "etf/list.json",
            "etf_latest": "analysis/etf/latest.json",
            "market_daily": "analysis/market/daily.json",
            "index_valuation_latest": "analysis/index/valuation_latest.json",
            "analysis_definitions": "analysis/metadata/analysis_definitions.json",
            "feature_definitions": "features/metadata/feature_definitions.json",
            "portfolio_scenarios": "portfolio/scenarios.json",
            "portfolio_periods": "portfolio/periods.json" if (OUTPUT / "portfolio" / "periods.json").is_file() else None,
            "portfolio_correlations": "portfolio/correlations.json",
            "robustness_scenarios": "robustness/scenarios.json",
            "robustness_periods": "robustness/periods.json",
            "robustness_rolling_windows": "robustness/rolling_windows.json",
            "provenance_index": "provenance/index.json" if provenance_index_path.is_file() else None,
        },
        "data_scope": {
            "backend": False,
            "api": False,
            "database": False,
            "static_json_only": True,
        },
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--commit", default=os.environ.get("GITHUB_SHA", "local"))
    parser.add_argument("--base-path", default="/quant/")
    args = parser.parse_args()
    if not (WEB / "index.html").is_file():
        raise SystemExit("web/index.html is missing")
    if OUTPUT.exists():
        shutil.rmtree(OUTPUT)
    OUTPUT.mkdir(parents=True, exist_ok=True)

    files = [
        ("etf/list.json", "etf/list.json"),
        ("status.json", "status.json"),
        ("analysis/etf/latest.json", "analysis/etf/latest.json"),
        ("analysis/market/daily.json", "analysis/market/daily.json"),
        ("analysis/index/valuation_latest.json", "analysis/index/valuation_latest.json"),
        ("analysis/metadata/analysis_definitions.json", "analysis/metadata/analysis_definitions.json"),
        ("features/metadata/feature_definitions.json", "features/metadata/feature_definitions.json"),
    ]
    for source, destination in files:
        compact_copy(SOURCE / source, destination)

    for source, destination in [
        ("features/etf", "features/etf"),
        ("klines", "klines"),
        ("valuation", "valuation"),
        ("backtests", "backtests"),
        ("portfolio", "portfolio"),
        ("robustness", "robustness"),
        ("provenance", "provenance"),
    ]:
        source_path = SOURCE / source
        if source_path.exists():
            tree_copy(source_path, destination)

    manifest = build_manifest(args.commit, args.base_path)
    (OUTPUT / "manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, separators=(",", ":"), allow_nan=False) + "\n",
        encoding="utf-8",
    )
    print(json.dumps({
        "status": "success",
        "etf_count": manifest["universe"]["etf_count"],
        "backtest_count": len(manifest["backtests"]),
        "latest_feature_date": manifest["latest_feature_date"],
        "data_version": manifest["data_version"],
    }, ensure_ascii=False))


if __name__ == "__main__":
    main()
