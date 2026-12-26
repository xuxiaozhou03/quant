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




CATEGORY_GROUPS = [
    {"id":"broad","name":"宽基指数","children":["沪深300","中证500","中证1000","中证2000","上证50","上证指数","上证180","中证800","A500","A50","创业板","科创50","科创100","北证50","深证100","其他宽基"]},
    {"id":"technology","name":"科技","children":["半导体","芯片","半导体设备","人工智能","机器人","云计算","软件","通信","算力","数据","网络安全","消费电子","卫星通信"]},
    {"id":"healthcare","name":"医药医疗","children":["创新药","中药","医疗器械","医疗服务","医疗","生物医药","生物科技","医药"]},
    {"id":"consumer","name":"消费","children":["白酒","食品饮料","食品","家电","汽车","消费","旅游","酒店","农业","养殖","畜牧","商贸零售"]},
    {"id":"finance","name":"金融","children":["证券","银行","保险","金融科技","非银","金融"]},
    {"id":"industry","name":"高端制造","children":["军工","航空航天","航天","电力设备","电网设备","电网","光伏","风电","储能","电池","新能源","专精特新","工业母机","智能制造"]},
    {"id":"resources","name":"周期资源","children":["有色金属","稀土","稀有金属","煤炭","钢铁","石油","化工","能源","建材","黄金股"]},
    {"id":"utilities","name":"公用事业","children":["公用事业","电力","环保","水务","基础设施"]},
    {"id":"realestate","name":"房地产建筑","children":["房地产","建筑装饰","建筑材料"]},
    {"id":"media","name":"传媒文化","children":["游戏","影视","传媒","出版","动漫","文化"]},
    {"id":"transport","name":"交通运输","children":["航空","机场","航运","港口","物流","交通运输"]},
    {"id":"strategy","name":"红利与策略","children":["红利低波","红利","低波","自由现金流","现金流","价值","成长","质量","动量","央企","国企"]},
    {"id":"crossborder","name":"跨境市场","children":["恒生科技","恒生互联网","恒生医疗","恒生消费","恒生央企","港股通互联网","港股通创新药","港股通科技","港股通红利","港股通央企红利","港股科技","港股红利","港股宽基","港股","纳斯达克","纳指","标普","道琼斯","日经","日本","美国","欧洲","亚太","全球","中韩"]},
    {"id":"commodity","name":"商品","children":["黄金","白银","豆粕","商品","有色商品","能源化工","原油","农产品"]},
    {"id":"bond","name":"债券","children":["短融","国债","地方债","政金债","信用债","可转债","利率债","债券"]},
    {"id":"currency","name":"货币","children":["货币"]},
    {"id":"other","name":"其他","children":["其他"]}
]
def classify_etf(etf: dict[str, Any]) -> tuple[str, str]:
    text = f"{etf.get('name') or ''} {etf.get('index_name') or ''}".lower()
    # Explicit exceptions avoid broad keyword collisions.
    if "黄金股" in text or "黄金股票" in text:
        return "resources", "黄金股"
    if any(k in text for k in ("黄金", "白银", "豆粕", "原油", "农产品", "商品")):
        return "commodity", next((c for c in CATEGORY_GROUPS[13]["children"] if c in text), "其他商品")
    if any(k in text for k in ("短融", "国债", "地方债", "政金债", "信用债", "可转债", "利率债", "债券")):
        return "bond", next((c for c in CATEGORY_GROUPS[14]["children"] if c in text), "其他债券")
    if "货币" in text:
        return "currency", "货币"
    # A-share thematic/factor ETFs should not be pulled into cross-border
    # merely because an index provider name contains "S&P" or "Hang Seng".
    if "a股" in text and not any(k in text for k in ("港股", "纳斯达克", "纳指", "道琼斯", "日经", "日本", "美国", "欧洲", "亚太", "全球", "中韩")):
        if any(k in text for k in ("电网设备", "专精特新", "新能源")):
            hit = next((c for c in CATEGORY_GROUPS[5]["children"] if c.lower() in text), None)
            if hit:
                return "industry", hit
        if any(k in text for k in ("红利", "低波", "自由现金流", "现金流", "价值", "成长", "质量", "动量", "央企", "国企")):
            hit = next((c for c in CATEGORY_GROUPS[11]["children"] if c.lower() in text), None)
            if hit:
                return "strategy", hit
    # Cross-border exposure takes precedence over sector/style keywords for
    # overseas or Hong Kong listings (e.g. Hong Kong dividend ETFs).
    if any(k in text for k in ("恒生", "港股", "纳斯达克", "纳指", "标普", "道琼斯", "日经", "日本", "美国", "欧洲", "亚太", "全球", "中韩")):
        return "crossborder", next((c for c in CATEGORY_GROUPS[12]["children"] if c in text), "其他跨境")
    # Thematic and factor categories take precedence over broad index names.
    for group in (CATEGORY_GROUPS[5], CATEGORY_GROUPS[1], CATEGORY_GROUPS[2], CATEGORY_GROUPS[3], CATEGORY_GROUPS[4], CATEGORY_GROUPS[6], CATEGORY_GROUPS[7], CATEGORY_GROUPS[8], CATEGORY_GROUPS[9], CATEGORY_GROUPS[10], CATEGORY_GROUPS[11]):
        hit = next((c for c in group["children"] if c.lower() in text), None)
        if hit:
            return group["id"], hit
    if any(k in text for k in ("沪深300", "中证500", "中证1000", "中证2000", "上证50", "上证180", "中证800", "中证a500", "中证a50", "创业板", "科创创业", "科创50", "科创100", "北证50", "深证100", "上证指数")):
        return "broad", next((c for c in CATEGORY_GROUPS[0]["children"] if c.lower() in text), "其他宽基")
    return "other", "其他"

def build_market_leaders() -> dict[str, Any]:
    """Build compact date-indexed leaders and subcategory breadth without duplicating full ETF history."""
    etfs = rows_by_fields(read_json(OUTPUT / "etf" / "list.json"))
    daily: dict[str, dict[str, Any]] = {}
    for etf in etfs:
        code = etf["code"]
        feature_path = OUTPUT / "features" / "etf" / f"{code}.json"
        if not feature_path.is_file():
            continue
        category_id, category_name = classify_etf(etf)
        parent_name = next((g["name"] for g in CATEGORY_GROUPS if g["id"] == category_id), "其他")
        for row in rows_by_fields(read_json(feature_path)):
            day = row.get("date")
            if not day:
                continue
            snapshot = daily.setdefault(day, {"sample_count": 0, "top": [], "bottom": [], "categories": {}})
            key = category_id + ":" + category_name
            group = snapshot["categories"].setdefault(key, {
                "category_id": category_id, "category_parent_name": parent_name,
                "category_name": category_name, "count": 0, "advancers": 0,
                "decliners": 0, "returns": [], "amount_ma_20d_total": 0.0, "amount_count": 0
            })
            group["count"] += 1
            value = row.get("return_1d")
            compact = {
                "code": code, "name": etf.get("name"), "category_id": category_id,
                "category_name": category_name, "category_parent_name": parent_name, "return_1d": value,
                "return_5d": row.get("return_5d"), "return_20d": row.get("return_20d"),
                "return_60d": row.get("return_60d")
            }
            if isinstance(value, (int, float)):
                snapshot["sample_count"] += 1
                group["returns"].append(value)
                group["advancers"] += value > 0
                group["decliners"] += value < 0
                top = snapshot["top"]
                bottom = snapshot["bottom"]
                top.append(compact)
                top.sort(key=lambda x: x["return_1d"], reverse=True)
                del top[10:]
                bottom.append(compact)
                bottom.sort(key=lambda x: x["return_1d"])
                del bottom[10:]
            amount = row.get("amount_ma_20d")
            if isinstance(amount, (int, float)):
                group["amount_ma_20d_total"] += amount
                group["amount_count"] += 1

    snapshots = []
    for day, snapshot in sorted(daily.items()):
        category_rows = []
        for group in snapshot["categories"].values():
            values = sorted(group.pop("returns"))
            group["mean_return_1d"] = sum(values) / len(values) if values else None
            group["median_return_1d"] = (
                (values[(len(values)-1)//2] + values[len(values)//2]) / 2 if values else None
            )
            category_rows.append(group)
        category_rows.sort(key=lambda x: (x["mean_return_1d"] is None, -(x["mean_return_1d"] or 0)))
        snapshots.append({
            "date": day, "sample_count": snapshot["sample_count"],
            "top": snapshot["top"], "bottom": snapshot["bottom"],
            "categories": category_rows
        })
    root = OUTPUT / "market" / "daily_leaders"
    root.mkdir(parents=True, exist_ok=True)
    years: dict[str, list[dict[str, Any]]] = {}
    for snapshot in snapshots:
        years.setdefault(snapshot["date"][:4], []).append(snapshot)
    index = {"schema_version": 1, "years": {}}
    for year, year_snapshots in sorted(years.items()):
        relative = f"market/daily_leaders/{year}.json"
        (OUTPUT / relative).write_text(
            json.dumps({"schema_version": 1, "dates": year_snapshots}, ensure_ascii=False, separators=(",", ":"), allow_nan=False) + "\n",
            encoding="utf-8"
        )
        index["years"][year] = relative
    (root / "index.json").write_text(
        json.dumps(index, ensure_ascii=False, separators=(",", ":")) + "\n",
        encoding="utf-8"
    )
    return {"path": "market/daily_leaders/index.json", "date_count": len(snapshots), "year_count": len(years)}


def build_manifest(commit_sha: str, base_path: str) -> dict[str, Any]:
    etf_list = read_json(OUTPUT / "etf" / "list.json")
    etf_latest = read_json(OUTPUT / "analysis" / "etf" / "latest.json")
    latest_by_code = {row["code"]: row for row in rows_by_fields(etf_latest)}
    etfs = []
    for etf in rows_by_fields(etf_list):
        code = etf["code"]
        index_code = etf.get("index_code")
        valuation_root = f"valuation/{index_code}" if index_code else None
        kline_path = OUTPUT / "klines" / f"{code}.json"
        kline_obj = read_json(kline_path) if kline_path.is_file() else {}
        kline_rows = kline_obj.get("data", [])
        latest_kline = dict(zip(kline_obj.get("fields", []), kline_rows[-1])) if kline_rows else {}
        etfs.append({
            "code": code,
            "name": etf.get("name"),
            "category_id": classify_etf(etf)[0],
            "category_name": classify_etf(etf)[1],
            "category_parent_name": next((g["name"] for g in CATEGORY_GROUPS if g["id"] == classify_etf(etf)[0]), "其他"),
            "scale": etf.get("scale"),
            "latest_price": latest_kline.get("close"),
            "latest_amount": latest_kline.get("amount"),
            "latest_volume": latest_kline.get("volume"),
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
            json.dumps({"schema_version": 1, "stages": provenance_items}, ensure_ascii=False, separators=(",", ":")) + "\n",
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
        "categories": CATEGORY_GROUPS,
        "backtests": backtests,
        "datasets": {
            "etf_list": "etf/list.json",
            "etf_latest": "analysis/etf/latest.json",
            "market_daily": "analysis/market/daily.json",
            "market_leaders_index": "market/daily_leaders/index.json",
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

    build_market_leaders()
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
