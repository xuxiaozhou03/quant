#!/usr/bin/env python3
"""Validate the generated static site data manifest and referenced assets."""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WEB = ROOT / "web"
DATA = WEB / "data"


def validate() -> dict[str, int]:
    manifest_path = DATA / "manifest.json"
    if not manifest_path.is_file():
        raise ValueError("web/data/manifest.json is missing")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    if manifest.get("schema_version") != 1 or manifest.get("data_scope", {}).get("static_json_only") is not True:
        raise ValueError("invalid static manifest metadata")
    if manifest.get("data_scope", {}).get("backend") is not False or manifest.get("data_scope", {}).get("api") is not False:
        raise ValueError("static site must not declare a backend or API")
    etfs = manifest.get("etfs")
    if not isinstance(etfs, list) or len(etfs) != manifest.get("universe", {}).get("etf_count"):
        raise ValueError("ETF manifest count mismatch")
    required = list(manifest.get("datasets", {}).values())
    for relative in required:
        if relative and not (DATA / relative).is_file():
            raise ValueError(f"manifest dataset missing: {relative}")
    for etf in etfs:
        for key in ("feature_path", "kline_path"):
            if not (DATA / etf[key]).is_file():
                raise ValueError(f"ETF asset missing: {etf['code']} {key}")
        for relative in etf.get("valuation_paths", {}).values():
            if relative and not (DATA / relative).is_file():
                raise ValueError(f"valuation asset missing: {etf['code']} {relative}")
    for run in manifest.get("backtests", []):
        for key in ("summary_path", "daily_path", "trades_path", "holdings_path", "config_path"):
            if not (DATA / run[key]).is_file():
                raise ValueError(f"backtest asset missing: {run['run_id']} {key}")
    for path in (WEB / "index.html", WEB / "styles.css", WEB / "app.js"):
        if not path.is_file():
            raise ValueError(f"static asset missing: {path.relative_to(ROOT)}")
    app = (WEB / "app.js").read_text(encoding="utf-8")
    if "/api/" in app or "localhost:" in app:
        raise ValueError("front end must not depend on a backend API")
    return {"etfs": len(etfs), "backtests": len(manifest.get("backtests", [])), "datasets": len(required)}


if __name__ == "__main__":
    import json
    print(json.dumps({"status": "success", **validate()}, ensure_ascii=False))
