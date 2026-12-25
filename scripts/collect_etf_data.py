#!/usr/bin/env python3
"""Fetch and validate ETF/index endpoints; no cookies or credentials required."""
from __future__ import annotations

import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

BASE = "https://hongsehuojian.com"
OUT = Path("output")
HEADERS = {
    "Accept": "application/json, text/plain, */*",
    "User-Agent": "Mozilla/5.0 (compatible; quant-etf-research/1.0)",
    "pro": "RedRocket-PC",
    "pla": "rr_Mac",
}
SECURITY_CODE = os.getenv("SECURITY_CODE", "510300.SH")
INDEX_CODE = os.getenv("INDEX_CODE", "000300.SH")


def get_json(path: str, params: dict[str, str]) -> dict:
    url = f"{BASE}{path}?{urllib.parse.urlencode(params)}"
    req = urllib.request.Request(url, headers=HEADERS)
    try:
        with urllib.request.urlopen(req, timeout=30) as response:
            status = response.status
            body = response.read()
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
    if not isinstance(payload, (dict, list)):
        raise RuntimeError(f"Unexpected JSON root type for {path}: {type(payload).__name__}")
    return {"requestUrl": url, "httpStatus": status, "data": payload}


def main() -> int:
    OUT.mkdir(exist_ok=True)
    now = datetime.now(timezone.utc).isoformat()
    checks = [
        ("etf-list", "/fundex-quote/allPage/findListByEtf", {
            "classA": "", "classB": "", "orderBy": "l.scale", "order": "desc",
            "searchValue": "", "isSelected": "", "pageNo": "1", "pageSize": "20", "position": "",
        }),
        ("kline", "/fundex-quote/line/kline", {
            "securityCode": SECURITY_CODE, "count": "-1000",
            "begin": datetime.now().strftime("%Y%m%d"), "period": "day", "adjust": "1",
            "ts": str(int(time.time() * 1000)),
        }),
    ]
    for kind in ("PE", "PB", "PS"):
        checks.append((f"valuation-{kind}", "/fundex-quote/index/valuation", {
            "securityCode": INDEX_CODE, "valuationType": kind,
            "timeInterval": "last_5_years", "ts": str(int(time.time() * 1000)),
        }))

    report = {"checkedAt": now, "securityCode": SECURITY_CODE, "indexCode": INDEX_CODE, "results": []}
    failed = False
    for name, path, params in checks:
        try:
            result = get_json(path, params)
            data = result["data"]
            # Keep raw response intact until the source schema is confirmed.
            (OUT / f"{name}.json").write_text(
                json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8"
            )
            report["results"].append({
                "name": name, "status": "passed", "httpStatus": result["httpStatus"],
                "rootType": type(data).__name__,
                "topLevelKeys": list(data.keys())[:50] if isinstance(data, dict) else None,
            })
            print(f"PASS {name}: HTTP 200, JSON {type(data).__name__}")
        except Exception as exc:  # surfaced in report and workflow logs
            failed = True
            report["results"].append({"name": name, "status": "failed", "error": str(exc)})
            print(f"FAIL {name}: {exc}", file=sys.stderr)

    report["overallStatus"] = "failed" if failed else "passed"
    (OUT / "validation-report.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
