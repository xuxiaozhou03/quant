#!/usr/bin/env python3
"""Collect normalized ETF research data; no cookies or credentials required."""
from __future__ import annotations
import json, os, sys, time, urllib.error, urllib.parse, urllib.request
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any

BASE = "https://hongsehuojian.com"
DATA, OUT = Path("data"), Path("output")
HEADERS = {"Accept":"application/json, text/plain, */*", "User-Agent":"Mozilla/5.0 (compatible; quant-etf-research/1.0)", "pro":"RedRocket-PC", "pla":"rr_Mac"}
SECURITY_CODE = os.getenv("SECURITY_CODE", "510300.SH").strip().upper()
INDEX_CODE = os.getenv("INDEX_CODE", "000300.SH").strip().upper()
ETF_PAGE_SIZE, KLINE_PAGE_SIZE = 20, 1000
MAX_ETF_PAGES, MAX_KLINE_PAGES = 500, 100

def request_json(path: str, params: dict[str, str]) -> dict[str, Any]:
    url = f"{BASE}{path}?{urllib.parse.urlencode(params)}"
    last_error = None
    for attempt in range(5):
        req = urllib.request.Request(url, headers=HEADERS)
        try:
            with urllib.request.urlopen(req, timeout=60) as response:
                status, body = response.status, response.read()
            if status != 200: raise RuntimeError(f"Unexpected HTTP {status} for {path}")
            payload = json.loads(body)
            if not isinstance(payload, dict) or str(payload.get("code")) != "200":
                raise RuntimeError(f"API-level failure for {path}: {str(payload)[:500]}")
            if not isinstance(payload.get("data"), (dict, list)):
                raise RuntimeError(f"Missing data envelope for {path}")
            return payload
        except urllib.error.HTTPError as exc:
            if exc.code not in (408, 425, 429, 500, 502, 503, 504):
                raise RuntimeError(f"HTTP {exc.code} for {path}: {exc.read(500)!r}") from exc
            last_error = exc
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:
            last_error = exc
        if attempt < 4:
            delay = min(30, 2 ** attempt * 2)
            print(f"Retry {attempt+1}/4 {path} in {delay}s: {last_error}", flush=True)
            time.sleep(delay)
    raise RuntimeError(f"Request failed after retries for {path}: {last_error}")

def number(v: Any) -> float | None:
    if v is None or v == "": return None
    try: return float(v)
    except (TypeError, ValueError): return None

def iso_date(v: Any) -> str:
    s = str(v or "")
    return f"{s[:4]}-{s[4:6]}-{s[6:]}" if len(s)==8 and s.isdigit() else s

def save_json(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, separators=(",", ":"), allow_nan=False)+"\n", encoding="utf-8")

def collect_etfs():
    endpoint="/fundex-quote/allPage/findListByEtf"
    base={"classA":"","classB":"","orderBy":"l.scale","order":"desc","searchValue":"","isSelected":"","pageSize":str(ETF_PAGE_SIZE),"position":""}
    raw_items, seen, total = [], set(), None
    for page in range(1, MAX_ETF_PAGES+1):
        d=request_json(endpoint,{**base,"pageNo":str(page)})["data"]
        batch=d.get("data") if isinstance(d,dict) else None
        if not isinstance(batch,list): raise RuntimeError(f"ETF page {page}: malformed data.data")
        if total is None:
            total=int(d.get("total",0))
            if total<=0: raise RuntimeError("ETF list returned invalid total")
        for row in batch:
            code=str(row.get("securityCode") or "").strip().upper()
            if not code or code in seen: continue
            seen.add(code)
            raw_items.append({"code":code,"name":row.get("securityName"),
                "scale":number(row.get("scale")),"index_name":row.get("trackingIndex"),"index_code":row.get("trackIndex"),
                "premium_rate_pct":number(row.get("premiumRate"))})
        print(f"ETF page {page}: {len(batch)} rows; unique {len(seen)}/{total}",flush=True)
        if len(seen)>=total: break
        if not batch: raise RuntimeError(f"ETF pagination stopped early at {len(seen)}/{total}")
        time.sleep(.2)
    else: raise RuntimeError("ETF pagination exceeded safety limit")
    if len(seen)!=total: raise RuntimeError(f"ETF pagination incomplete: {len(seen)}/{total}")

    # Keep only ETFs with scale > 30 million, an index code, and a non-bond index.
    eligible = []
    no_index_code = bond_index = removed_scale = 0
    for item in raw_items:
        scale=item.get("scale")
        if scale is None or scale <= 30_000_000:
            removed_scale += 1
            continue
        index_code=str(item.get("index_code") or "").strip()
        index_name=str(item.get("index_name") or "")
        if not index_code:
            no_index_code += 1
            continue
        if "债" in index_name:
            bond_index += 1
            continue
        item["index_code"]=index_code
        eligible.append(item)

    # Keep the largest-scale ETF for each tracked index.
    by_index = {}
    for item in eligible:
        key=item["index_code"]
        current=by_index.get(key)
        scale=item["scale"] if item["scale"] is not None else float("-inf")
        current_scale=(current["scale"] if current and current["scale"] is not None else float("-inf"))
        if current is None or scale>current_scale:
            by_index[key]=item
    items=sorted(by_index.values(),key=lambda x:(x["scale"] is not None, x["scale"] or 0),reverse=True)
    stats={"pages":page,"total":total,"source_collected":len(raw_items),
           "removed_scale_missing_or_le_30m":removed_scale,
           "removed_no_index_code":no_index_code,"removed_bond_index":bond_index,
           "removed_same_index":len(eligible)-len(items),"collected":len(items)}
    print(f"ETF shrink: {len(raw_items)} source -> {len(items)} kept; "
          f"scale missing/<=30m {removed_scale}, no index {no_index_code}, bond index {bond_index}, duplicate index {len(eligible)-len(items)}",flush=True)
    return items,stats

def parse_kline_page(code: str, begin: str):
    d=request_json("/fundex-quote/line/kline",{"securityCode":code,"count":f"-{KLINE_PAGE_SIZE}","begin":begin,"period":"day","adjust":"1","ts":str(int(time.time()*1000))})["data"]
    cols=[x.strip() for x in str(d.get("columns","")).split(",")]
    raw=d.get("items")
    if not cols or not isinstance(raw,str): raise RuntimeError(f"K-line schema invalid: {code}")
    out=[]
    for line in raw.split(";"):
        if not line.strip(): continue
        vals=line.split(",")
        if len(vals)!=len(cols): raise RuntimeError(f"K-line column mismatch {len(vals)} != {len(cols)}")
        r=dict(zip(cols,vals))
        if not r.get("tradeDate"): continue
        out.append({"date":iso_date(r.get("tradeDate")),"open":number(r.get("open")),
            "high":number(r.get("high")),"low":number(r.get("low")),"close":number(r.get("close")),
            "volume":number(r.get("volume")),"amount":number(r.get("amount")),"change":number(r.get("change")),
            "change_pct":number(r.get("changePercent"))})
    return out

def collect_klines(code: str):
    anchor=date.today(); rows_by_date={}
    for page in range(1,MAX_KLINE_PAGES+1):
        batch=parse_kline_page(code,anchor.strftime("%Y%m%d"))
        if not batch: break
        before=len(rows_by_date)
        for row in batch: rows_by_date.setdefault(row["date"],row)
        oldest=min(date.fromisoformat(x["date"]) for x in batch)
        print(f"K-line page {page}: {len(batch)} rows; oldest {oldest}; unique {len(rows_by_date)}",flush=True)
        if len(batch)<KLINE_PAGE_SIZE: break
        next_anchor=oldest-timedelta(days=1)
        if next_anchor>=anchor or len(rows_by_date)==before: raise RuntimeError("K-line pagination made no backward progress")
        anchor=next_anchor; time.sleep(.2)
    else: raise RuntimeError("K-line pagination exceeded safety limit")
    rows=[rows_by_date[k] for k in sorted(rows_by_date)]
    if not rows: raise RuntimeError(f"No K-line data for {code}")
    return rows,{"pages":page,"count":len(rows),"start":rows[0]["date"],"end":rows[-1]["date"],"adjustment":"前复权"}

def collect_valuation(index_code: str):
    result={}
    for kind in ("PE","PB","PS"):
        d=request_json("/fundex-quote/index/valuation",{"securityCode":index_code,"valuationType":kind,"timeInterval":"last_5_years","ts":str(int(time.time()*1000))})["data"]
        raw=d.get("items")
        if not isinstance(raw,list) or not raw: raise RuntimeError(f"{kind} valuation has no history")
        series=[{"date":iso_date(x.get("tradeDate")),"value":number(x.get("valuationValue")),
                 "historical_percentile":number(x.get("historicalPercentile"))} for x in raw]
        series.sort(key=lambda x:x["date"])
        result[kind]={"fields":["date","value","historical_percentile"],
                      "data":[[x["date"],x["value"],x["historical_percentile"]] for x in series]}
        print(f"Valuation {kind}: {len(series)} points",flush=True)
    return result

def main():
    OUT.mkdir(exist_ok=True)
    report={"started_at":datetime.now(timezone.utc).isoformat(),"security_code":SECURITY_CODE,"index_code":INDEX_CODE,"checks":{},"overall_status":"failed"}
    try:
        etfs,stats=collect_etfs()
        selected=next((x for x in etfs if x["code"]==SECURITY_CODE),None)
        if selected is None: raise RuntimeError(f"ETF {SECURITY_CODE} not found in complete list")
        klines,kstats=collect_klines(SECURITY_CODE)
        valuations=collect_valuation(INDEX_CODE)
        # Write only after every dataset has been fetched and validated: no partial final data.
        etf_fields=["code","name","scale","index_name","index_code","premium_rate_pct"]
        save_json(DATA/"etf"/"list.json",{"fields":etf_fields,
            "data":[[x.get(k) for k in etf_fields] for x in etfs]})
        kline_fields=["date","open","high","low","close","volume","amount","change","change_pct"]
        save_json(DATA/"klines"/f"{SECURITY_CODE}.json",{"code":SECURITY_CODE,"adjustment":"前复权",
            "fields":kline_fields,"data":[[x.get(k) for k in kline_fields] for x in klines]})
        save_json(DATA/"index"/f"{INDEX_CODE}.json",{"index_code":INDEX_CODE,"valuation":valuations})
        report["checks"]={"etf_list":{"status":"passed",**stats},"kline":{"status":"passed",**kstats},
                          "valuation":{"status":"passed",**{k:len(v["data"]) for k,v in valuations.items()}}}
        report["overall_status"]="passed"
        print("PASS normalized final datasets written to data/",flush=True)
        return 0
    except Exception as exc:
        report["error"]=str(exc); print(f"FAIL collection: {exc}",file=sys.stderr,flush=True); return 1
    finally:
        report["finished_at"]=datetime.now(timezone.utc).isoformat()
        save_json(OUT/"validation-report.json",report)

if __name__=="__main__": raise SystemExit(main())
