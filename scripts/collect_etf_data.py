#!/usr/bin/env python3
"""Collect normalized ETF research data; no cookies or credentials required."""
from __future__ import annotations

import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any

BASE = "https://hongsehuojian.com"
DATA = Path("data")
OUT = Path("output")
HEADERS = {
    "Accept": "application/json, text/plain, */*",
    "User-Agent": "Mozilla/5.0 (compatible; quant-etf-research/1.0)",
    "pro": "RedRocket-PC",
    "pla": "rr_Mac",
}
SECURITY_CODE = os.getenv("SECURITY_CODE", "510300.SH").strip().upper()
INDEX_CODE = os.getenv("INDEX_CODE", "000300.SH").strip().upper()
ETF_PAGE_SIZE = 20
KLINE_PAGE_SIZE = 1000
MAX_ETF_PAGES = 500
MAX_KLINE_PAGES = 100


def request_json(path: str, params: dict[str, str]) -> dict[str, Any]:
    url = f"{BASE}{path}?{urllib.parse.urlencode(params)}"
    req = urllib.request.Request(url, headers=HEADERS)
    try:
        with urllib.request.urlopen(req, timeout=45) as response:
            status, body = response.status, response.read()
    except urllib.error.HTTPError as exc:
        raise RuntimeError(f"HTTP {exc.code} for {path}: {exc.read(500)!r}") from exc
    except urllib.error.URLError as exc:
        raise RuntimeError(f"Request failed for {path}: {exc}") from exc
    if status != 200:
        raise RuntimeError(f"Unexpected HTTP status {status} for {path}")
    try:
        payload = json.loads(body)
    except json.JSONDecodeError as exc:
        raise RuntimeError(f"Non-JSON response for {path}: {body[:300]!r}") from exc
    if not isinstance(payload, dict) or str(payload.get("code")) != "200":
        raise RuntimeError(f"API-level failure for {path}: {str(payload)[:500]}")
    if not isinstance(payload.get("data"), (dict, list)):
        raise RuntimeError(f"Missing data envelope for {path}")
    return payload


def number(value: Any) -> float | None:
    if value is None or value == "":
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def iso_date(value: Any) -> str:
    raw = str(value or "")
    if len(raw) == 8 and raw.isdigit():
        return f"{raw[:4]}-{raw[4:6]}-{raw[6:]}"
    return raw


def save_json(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False) + "\n", encoding="utf-8")


def collect_etfs() -> tuple[list[dict[str, Any]], dict[str, Any]]:
    path = "/fundex-quote/allPage/findListByEtf"
    base = {
        "classA": "", "classB": "", "orderBy": "l.scale", "order": "desc",
        "searchValue": "", "isSelected": "", "pageSize": str(ETF_PAGE_SIZE), "position": "",
    }
    items: list[dict[str, Any]] = []
    seen: set[str] = set()
    total: int | None = None
    pages = 0
    while pages < MAX_ETF_PAGES:
        pages += 1
        payload = request_json(path, {**base, "pageNo": str(pages)})
        data = payload["data"]
        batch = data.get("data") if isinstance(data, dict) else None
        if not isinstance(batch, list):
            raise RuntimeError(f"ETF page {pages}: data.data is not a list")
        if total is None:
            total = int(data.get("total", 0))
            if total <= 0:
                raise RuntimeError("ETF list returned a non-positive total")
        for row in batch:
            code = str(row.get("securityCode") or "").strip().upper()
            if not code or code in seen:
                continue
            seen.add(code)
            items.append({
                "code": code,
                "name": row.get("securityName"),
                "full_name": row.get("securityFullName"),
                "scale": number(row.get("scale")),
                "tracking_index": row.get("trackingIndex"),
                "index_code": row.get("trackIndex"),
                "price": number(row.get("price")),
                "amount": number(row.get("amount")),
                "premium_rate_pct": number(row.get("premiumRate")),
                "change_pct": number(row.get("changePercent")),
                "trade_date": datetime.fromtimestamp(row["tradeDate"] / 1000, timezone.utc).date().isoformat()
                    if isinstance(row.get("tradeDate"), (int, float)) else None,
                "valuation_level": row.get("trackValuationLevelName"),
                "valuation_percentile": number(row.get("valuePercent")),
            })
        print(f"ETF page {pages}: {len(batch)} rows; collected {len(items)}/{total}")
        if len(items) >= total or not batch:
            break
        time.sleep(0.15)
    if pages >= MAX_ETF_PAGES and total and len(items) < total:
        raise RuntimeError("ETF pagination exceeded safety limit")
    if total is None or len(items) != total:
        raise RuntimeError(f"ETF pagination incomplete: collected {len(items)}, API total {total}")
    return items, {"pages": pages, "total": total, "collected": len(items)}


def parse_kline_page(security_code: str, begin: str) -> list[dict[str, Any]]:
    payload = request_json("/fundex-quote/line/kline", {
        "securityCode": security_code, "count": f"-{KLINE_PAGE_SIZE}", "begin": begin,
        "period": "day", "adjust": "1", "ts": str(int(time.time() * 1000)),
    })
    data = payload["data"]
    columns = [x.strip() for x in str(data.get("columns", "")).split(",")]
    raw_items = data.get("items")
    if not columns or not isinstance(raw_items, str):
        raise RuntimeError(f"K-line schema invalid for {security_code}")
    rows: list[dict[str, Any]] = []
    for line in raw_items.split(";"):
        if not line.strip():
            continue
        values = line.split(",")
        if len(values) != len(columns):
            raise RuntimeError(f"K-line column mismatch: expected {len(columns)}, got {len(values)}")
        raw = dict(zip(columns, values))
        if not raw.get("tradeDate"):
            continue
        rows.append({
            "date": iso_date(raw.get("tradeDate")),
            "weekday": raw.get("week"),
            "open": number(raw.get("open")),
            "high": number(raw.get("high")),
            "low": number(raw.get("low")),
            "close": number(raw.get("close")),
            "volume": number(raw.get("volume")),
            "amount": number(raw.get("amount")),
            "change": number(raw.get("change")),
            "change_pct": number(raw.get("changePercent")),
        })
    return rows


def collect_klines(code: str) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    anchor = date.today()
    all_rows: dict[str, dict[str, Any]] = {}
    pages = 0
    for pages in range(1, MAX_KLINE_PAGES + 1):
        batch = parse_kline_page(code, anchor.strftime("%Y%m%d"))
        if not batch:
            break
        new_rows = 0
        for row in batch:
            if row["date"] not in all_rows:
                all_rows[row["date"]] = row
                new_rows += 1
        oldest = min(date.fromisoformat(row["date"]) for row in batch)
        print(f"K-line page {pages}: {len(batch)} rows, oldest {oldest}, unique {len(all_rows)}")
        if len(batch) < KLINE_PAGE_SIZE:
            break
        next_anchor = oldest - timedelta(days=1)
        if next_anchor >= anchor or new_rows == 0:
            raise RuntimeError(f"K-line pagination made no backward progress for {code}")
        anchor = next_anchor
        time.sleep(0.15)
    else:
        raise RuntimeError(f"K-line pagination exceeded {MAX_KLINE_PAGES} pages")
    rows = [all_rows[k] for k in sorted(all_rows)]
    if not rows:
        raise RuntimeError(f"No K-line data returned for {code}")
    return rows, {"pages": pages, "count": len(rows), "start": rows[0]["date"], "end": rows[-1]["date"], "adjust": "前复权"}


def collect_valuation(index_code: str) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for kind in ("PE", "PB", "PS"):
        payload = request_json("/fundex-quote/index/valuation", {
            "securityCode": index_code, "valuationType": kind,
            "timeInterval": "last_5_years", "ts": str(int(time.time() * 1000)),
        })
        data = payload["data"]
        raw_items = data.get("items")
        if not isinstance(raw_items, list) or not raw_items:
            raise RuntimeError(f"{kind} valuation has no historical items for {index_code}")
        # Keep only the non-duplicative time series: date, valuation multiple and historical percentile.
        series = []
        for item in raw_items:
            series.append({
                "date": iso_date(item.get("tradeDate")),
                "value": number(item.get("valuationValue")),
                "historical_percentile": number(item.get("historicalPercentile")),
            })
        series.sort(key=lambda x: x["date"])
        result[kind] = series
        print(f"Valuation {kind}: {len(series)} observations")
    return result


def main() -> int:
    OUT.mkdir(exist_ok=True)
    started = datetime.now(timezone.utc).isoformat()
    report: dict[str, Any] = {
        "started_at": started, "security_code": SECURITY_CODE, "index_code": INDEX_CODE,
        "checks": {}, "overall_status": "failed",
    }
    try:
        etfs, etf_stats = collect_etfs()
        save_json(DATA / "etf" / "list.json", {
            "updated_at": datetime.now(timezone.utc).isoformat(), "count": len(etfs), "items": etfs,
        })
        report["checks"]["etf_list"] = {"status": "passed", **etf_stats}

        selected = next((x for x in etfs if x["code"] == SECURITY_CODE), None)
        if selected is None:
            raise RuntimeError(f"Requested ETF {SECURITY_CODE} was not found in complete ETF list")
        klines, kline_stats = collect_klines(SECURITY_CODE)
        save_json(DATA / "etf" / f"{SECURITY_CODE}.json", {
            "updated_at": datetime.now(timezone.utc).isoformat(),
            "etf": selected, "adjustment": "前复权", "klines": klines,
        })
        report["checks"]["kline"] = {"status": "passed", **kline_stats}

        valuations = collect_valuation(INDEX_CODE)
        save_json(DATA / "index" / f"{INDEX_CODE}.json", {
            "updated_at": datetime.now(timezone.utc).isoformat(),
            "index_code": INDEX_CODE, "valuation": valuations,
        })
        report["checks"]["valuation"] = {
            "status": "passed",
            **{kind: len(series) for kind, series in valuations.items()},
        }
        report["overall_status"] = "passed"
        print("PASS normalized final datasets written to data/")
        return 0
    except Exception as exc:
        report["error"] = str(exc)
        print(f"FAIL collection: {exc}", file=sys.stderr)
        return 1
    finally:
        report["finished_at"] = datetime.now(timezone.utc).isoformat()
        save_json(OUT / "validation-report.json", report)


if __name__ == "__main__":
    raise SystemExit(main())
