#!/usr/bin/env python3
"""Collect all eligible ETF research data with persistent task state."""
from __future__ import annotations
import json, os, sys, time, urllib.error, urllib.parse, urllib.request, subprocess, threading
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any

BASE = "https://hongsehuojian.com"
DATA, OUT = Path("data"), Path("output")
STATUS_PATH = DATA / "status.json"
HEADERS = {"Accept":"application/json, text/plain, */*", "User-Agent":"Mozilla/5.0 (compatible; quant-etf-research/1.0)", "pro":"RedRocket-PC", "pla":"rr_Mac"}
ETF_PAGE_SIZE, KLINE_PAGE_SIZE = 500, 1000
MAX_ETF_PAGES, MAX_KLINE_PAGES = 500, 100
REQUEST_GAP_SECONDS = 0.5  # Conservative global ceiling: up to 2 request starts/second
KLINE_GAP_SECONDS = 1.5
RETRY_DELAYS = [3600, 21600, 86400]
LAST_REQUEST_AT = 0.0
REQUEST_LOCK = threading.Lock()
STATUS_LOCK = threading.Lock()
MAX_WORKERS = 6
CHECKPOINT_EVERY = 5
CHECKPOINT_INTERVAL_SECONDS = 120
MAX_TASK_SECONDS = 1800
FORCE = os.getenv("FORCE", "false").strip().lower() in ("1", "true", "yes", "on")

def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()

def request_json(path: str, params: dict[str, str]) -> dict[str, Any]:
    global LAST_REQUEST_AT
    url = f"{BASE}{path}?{urllib.parse.urlencode(params)}"
    last_error = None
    for attempt in range(5):
        # Serialize request starts to respect the upstream API rate limit while
        # allowing in-flight responses to overlap across worker threads.
        with REQUEST_LOCK:
            wait = REQUEST_GAP_SECONDS - (time.monotonic() - LAST_REQUEST_AT)
            if wait > 0: time.sleep(wait)
            LAST_REQUEST_AT = time.monotonic()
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

def load_json(path: Path, default: Any) -> Any:
    try: return json.loads(path.read_text(encoding="utf-8"))
    except (FileNotFoundError, json.JSONDecodeError, OSError): return default

def save_json(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(value, ensure_ascii=False, separators=(",", ":"), allow_nan=False)+"\n", encoding="utf-8")
    tmp.replace(path)

def read_status() -> dict[str, Any]:
    value = load_json(STATUS_PATH, {"version":1,"tasks":{}})
    if not isinstance(value, dict) or not isinstance(value.get("tasks"), dict):
        value = {"version":1,"tasks":{}}
    value.setdefault("version", 1)
    return value

def write_status(status: dict[str, Any]) -> None:
    status["updated_at"] = now_iso()
    save_json(STATUS_PATH, status)

def retry_due(task: dict[str, Any]) -> bool:
    value = task.get("next_retry_at")
    if not value: return True
    try: return datetime.fromisoformat(value) <= datetime.now(timezone.utc)
    except (TypeError, ValueError): return True

def update_task(status: dict[str, Any], key: str, state: str, **extra: Any) -> None:
    tasks = status.setdefault("tasks", {})
    old = tasks.get(key, {})
    attempts = int(old.get("attempts", 0))
    record = {**old, "status":state, "last_attempt_at":now_iso(), **extra}
    if state == "success":
        record.update({"attempts":0, "next_retry_at":None, "last_error":None})
    elif state in ("partial", "empty", "failed"):
        attempts += 1
        delay = RETRY_DELAYS[min(attempts-1, len(RETRY_DELAYS)-1)]
        record.update({"attempts":attempts,
                       "next_retry_at":(datetime.now(timezone.utc)+timedelta(seconds=delay)).isoformat()})
    tasks[key] = record
    write_status(status)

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
            raw_items.append({"code":code,"name":row.get("securityName"),"scale":number(row.get("scale")),
                "index_name":row.get("trackingIndex"),"index_code":row.get("trackIndex"),
                "premium_rate_pct":number(row.get("premiumRate"))})
        print(f"ETF page {page}: {len(batch)} rows; unique {len(seen)}/{total}",flush=True)
        if len(seen)>=total: break
        if not batch: raise RuntimeError(f"ETF pagination stopped early at {len(seen)}/{total}")
        time.sleep(.2)
    else: raise RuntimeError("ETF pagination exceeded safety limit")
    # The upstream total can lag the actual paginated rows by one or more entries.
    # Treat the list as complete once we have reached or exceeded the reported total.
    if len(seen)<total: raise RuntimeError(f"ETF pagination incomplete: {len(seen)}/{total}")

    eligible, no_index_code, bond_index, removed_scale = [], 0, 0, 0
    for item in raw_items:
        scale=item.get("scale")
        if scale is None or scale<=30_000_000:
            removed_scale+=1
            continue
        index_code=str(item.get("index_code") or "").strip()
        index_name=str(item.get("index_name") or "")
        if not index_code:
            no_index_code+=1
            continue
        if "债" in index_name:
            bond_index+=1
            continue
        item["index_code"]=index_code
        eligible.append(item)
    by_index={}
    for item in eligible:
        key=item["index_code"]
        if key not in by_index or item["scale"]>by_index[key]["scale"]:
            by_index[key]=item
    items=sorted(by_index.values(),key=lambda x:x["scale"],reverse=True)
    stats={"pages":page,"total":total,"source_collected":len(raw_items),
        "removed_scale_missing_or_le_30m":removed_scale,"removed_no_index_code":no_index_code,
        "removed_bond_index":bond_index,"removed_same_index":len(eligible)-len(items),"collected":len(items)}
    fields=["code","name","scale","index_name","index_code","premium_rate_pct"]
    save_json(DATA/"etf"/"list.json",{"fields":fields,"data":[[x.get(k) for k in fields] for x in items]})
    print(f"ETF list saved: {len(items)} retained from {len(raw_items)} source rows",flush=True)
    return items, stats

def parse_kline_page(code: str, begin: str):
    d=request_json("/fundex-quote/line/kline",{"securityCode":code,"count":f"-{KLINE_PAGE_SIZE}","begin":begin,
        "period":"day","adjust":"1","ts":str(int(time.time()*1000))})["data"]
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
        out.append({"date":iso_date(r.get("tradeDate")),"open":number(r.get("open")),"high":number(r.get("high")),
            "low":number(r.get("low")),"close":number(r.get("close")),"volume":number(r.get("volume")),
            "amount":number(r.get("amount")),"change":number(r.get("change")),"change_pct":number(r.get("changePercent"))})
    return out

def read_existing_klines(code: str) -> dict[str, dict[str, Any]]:
    path=DATA/"klines"/f"{code}.json"
    obj=load_json(path,{})
    fields=obj.get("fields",[]) if isinstance(obj,dict) else []
    rows={}
    if isinstance(obj,dict) and isinstance(obj.get("data"),list):
        for values in obj["data"]:
            if isinstance(values,list) and len(values)==len(fields):
                row=dict(zip(fields,values))
                if row.get("date"): rows[row["date"]]=row
    return rows

def collect_klines(code: str, force: bool):
    task_started=time.monotonic()
    existing=read_existing_klines(code)
    rows_by_date={} if force else dict(existing)
    anchor=date.today()
    if force or not existing:
        for page in range(1,MAX_KLINE_PAGES+1):
            if time.monotonic()-task_started > MAX_TASK_SECONDS:
                raise TimeoutError(f"K-line task exceeded {MAX_TASK_SECONDS}s: {code}")
            batch=parse_kline_page(code,anchor.strftime("%Y%m%d"))
            if not batch: break
            for row in batch: rows_by_date[row["date"]]=row
            oldest=min(date.fromisoformat(x["date"]) for x in batch)
            print(f"{code} full K-line page {page}: {len(batch)} rows; oldest {oldest}",flush=True)
            if len(batch)<KLINE_PAGE_SIZE: break
            next_anchor=oldest-timedelta(days=1)
            if next_anchor>=anchor: raise RuntimeError("K-line pagination made no backward progress")
            anchor=next_anchor
            time.sleep(KLINE_GAP_SECONDS)
        else: raise RuntimeError(f"K-line pagination exceeded safety limit: {code}")
    else:
        # The source endpoint returns the latest window ending at the supplied date.
        if time.monotonic()-task_started > MAX_TASK_SECONDS:
            raise TimeoutError(f"K-line task exceeded {MAX_TASK_SECONDS}s: {code}")
        batch=parse_kline_page(code,anchor.strftime("%Y%m%d"))
        for row in batch: rows_by_date[row["date"]]=row
        print(f"{code} incremental K-line window: {len(batch)} rows merged",flush=True)
    if not rows_by_date: raise RuntimeError(f"No K-line data for {code}")
    fields=["date","open","high","low","close","volume","amount","change","change_pct"]
    rows=[rows_by_date[k] for k in sorted(rows_by_date)]
    save_json(DATA/"klines"/f"{code}.json",{"code":code,"adjustment":"前复权","fields":fields,
        "data":[[x.get(k) for k in fields] for x in rows]})
    return {"count":len(rows),"start":rows[0]["date"],"end":rows[-1]["date"],"fetched_window":len(batch)}


def valuation_path(index_code: str, kind: str) -> Path:
    return DATA/"valuation"/index_code/f"{kind}.json"

def read_existing_valuation(index_code: str) -> dict[str, Any]:
    result={}
    for kind in ("PE","PB","PS"):
        obj=load_json(valuation_path(index_code,kind),{})
        if isinstance(obj,dict) and isinstance(obj.get("data"),list):
            result[kind]=obj
    return result

def collect_valuation(index_code: str, force: bool):
    existing=read_existing_valuation(index_code)
    outcomes={}
    points={}
    for kind in ("PE","PB","PS"):
        try:
            d=request_json("/fundex-quote/index/valuation",{"securityCode":index_code,"valuationType":kind,
                "timeInterval":"last_5_years","ts":str(int(time.time()*1000))})["data"]
            raw=d.get("items")
            if not isinstance(raw,list) or not raw:
                outcomes[kind]="empty"
                points[kind]=len(existing.get(kind,{}).get("data",[]))
            else:
                series=[{"date":iso_date(x.get("tradeDate")),"value":number(x.get("valuationValue")),
                    "historical_percentile":number(x.get("historicalPercentile"))} for x in raw if x.get("tradeDate")]
                merged={} if force else {x[0]:x for x in existing.get(kind,{}).get("data",[]) if isinstance(x,list) and x}
                for x in series:
                    merged[x["date"]]=[x["date"],x["value"],x["historical_percentile"]]
                rows=[merged[k] for k in sorted(merged)]
                if rows:
                    # Persist each successful series immediately; a later PE/PB/PS failure
                    # must not prevent already-collected data from reaching the repository.
                    save_json(valuation_path(index_code,kind),{"index_code":index_code,"valuation_type":kind,
                        "fields":["date","value","historical_percentile"],"data":rows})
                    outcomes[kind]="success"
                else:
                    outcomes[kind]="empty"
                points[kind]=len(rows)
        except Exception as exc:
            outcomes[kind]="failed"
            points[kind]=len(existing.get(kind,{}).get("data",[]))
            print(f"Valuation {index_code} {kind} failed: {exc}",file=sys.stderr,flush=True)
    good=sum(v=="success" for v in outcomes.values())
    if good==3: state="success"
    elif good>0: state="partial"
    elif all(v=="empty" for v in outcomes.values()): state="empty"
    else: state="failed"
    dates=[row[0] for kind in ("PE","PB","PS")
        for row in load_json(valuation_path(index_code,kind),{}).get("data",[])
        if isinstance(row,list) and row and row[0]]
    return state, {"series_status":outcomes,"last_success_date":max(dates) if dates else None,
        "series_points":points}

def checkpoint_push(reason: str) -> None:
    """Persist completed task files during the run so cancellation loses little work."""
    try:
        subprocess.run(["git","add","data/"],check=True,stdout=subprocess.DEVNULL)
        staged=subprocess.run(["git","diff","--cached","--quiet"])
        if staged.returncode == 0:
            return
        subprocess.run(["git","config","user.name","github-actions[bot]"],check=True)
        subprocess.run(["git","config","user.email","41898282+github-actions[bot]@users.noreply.github.com"],check=True)
        subprocess.run(["git","commit","-m",f"data: checkpoint ETF collection ({reason})"],check=True,
                       stdout=subprocess.DEVNULL)
        # Concurrency is serialized by the workflow. Rebase defensively in case
        # the default branch moved between checkout and this checkpoint.
        pushed=subprocess.run(["git","push"],capture_output=True,text=True)
        if pushed.returncode:
            subprocess.run(["git","pull","--rebase","origin",os.getenv("GITHUB_REF_NAME","main")],check=True)
            subprocess.run(["git","push"],check=True)
        print(f"Checkpoint pushed: {reason}",flush=True)
    except Exception as exc:
        # A checkpoint failure must not discard local results or stop other tasks.
        print(f"WARNING checkpoint push failed ({reason}): {exc}",file=sys.stderr,flush=True)


def run():
    OUT.mkdir(exist_ok=True)
    DATA.mkdir(exist_ok=True)
    status=read_status()
    report={"started_at":now_iso(),"force":FORCE,"checks":{},"overall_status":"failed"}
    active_run=status.get("active_run",{})
    resume_force=bool(FORCE and active_run.get("mode")=="force" and not active_run.get("completed"))
    if FORCE and not resume_force:
        status["active_run"]={"mode":"force","run_id":os.getenv("GITHUB_RUN_ID") or now_iso(),
                              "started_at":now_iso(),"completed":False}
        # A fresh force run must redo previous successes, but never deletes old files.
        for key, old in list(status.get("tasks",{}).items()):
            status["tasks"][key]={**old,"status":"pending","attempts":0,"next_retry_at":None,"last_error":None}
        write_status(status)
    elif not FORCE:
        status["active_run"]={"mode":"incremental","run_id":os.getenv("GITHUB_RUN_ID") or now_iso(),
                              "started_at":now_iso(),"completed":False}
        write_status(status)
    try:
        update_task(status,"etfs","running")
        try:
            etfs, stats=collect_etfs()
            update_task(status,"etfs","success",last_success_date=date.today().isoformat(),**stats)
            report["checks"]["etfs"]={"status":"success",**stats}
        except Exception as exc:
            update_task(status,"etfs","failed",last_error=str(exc))
            raise
        tasks=[(f"{x['code']}_kline","kline",x["code"]) for x in etfs]
        index_codes=sorted({x["index_code"] for x in etfs})
        tasks += [(f"{x}_valuation","valuation",x) for x in index_codes]
        active={key for key,_,_ in tasks}
        for key in list(status["tasks"]):
            if key not in active and key!="etfs":
                status["tasks"][key]["status"]="obsolete"
        write_status(status)
        checkpoint_push("initialized")
        counts={"success":0,"partial":0,"empty":0,"failed":0,"skipped":0}
        completed_since_checkpoint=0
        pending=[]
        for key,kind,code in tasks:
            old=status["tasks"].get(key,{})
            if FORCE and resume_force and old.get("status")=="success":
                counts["skipped"]+=1
                continue
            if not FORCE and old.get("status") in ("failed","empty","partial") and not retry_due(old):
                counts["skipped"]+=1
                continue
            pending.append((key,kind,code))
        def execute(task):
            key,kind,code=task
            task_started=time.monotonic()
            with STATUS_LOCK:
                update_task(status,key,"running")
            print(f"Task started: {key}",flush=True)
            try:
                if kind=="kline":
                    details=collect_klines(code,FORCE)
                    return key,kind,"success",details,None
                state,details=collect_valuation(code,FORCE)
                return key,kind,state,details,None
            except Exception as exc:
                return key,kind,"failed",{},str(exc)
            finally:
                print(f"Task finished: {key} elapsed={time.monotonic()-task_started:.1f}s",flush=True)
        # Mark each task running only when a worker actually starts it.
        print(f"Dispatching {len(pending)} tasks with max_workers={MAX_WORKERS}; resumed={resume_force}; checkpoint_every={CHECKPOINT_EVERY} tasks or {CHECKPOINT_INTERVAL_SECONDS}s",flush=True)
        last_checkpoint=time.monotonic()
        with ThreadPoolExecutor(max_workers=MAX_WORKERS) as pool:
            futures=[pool.submit(execute,t) for t in pending]
            for future in as_completed(futures):
                key,kind,state,details,error=future.result()
                if error:
                    with STATUS_LOCK:
                        update_task(status,key,"failed",last_error=error)
                    counts["failed"]+=1
                    print(f"Task {key} failed: {error}",file=sys.stderr,flush=True)
                else:
                    with STATUS_LOCK:
                        if kind=="kline":
                            update_task(status,key,"success",last_success_date=details["end"],**details)
                        else:
                            update_task(status,key,state,**details)
                    counts[state]+=1
                completed_since_checkpoint+=1
                print(f"Progress: {completed_since_checkpoint}/{len(pending)} newly completed in this run; counts={counts}",flush=True)
                now_mono=time.monotonic()
                if (completed_since_checkpoint % CHECKPOINT_EVERY == 0 or
                        now_mono-last_checkpoint >= CHECKPOINT_INTERVAL_SECONDS):
                    checkpoint_push(f"{completed_since_checkpoint}-tasks")
                    last_checkpoint=time.monotonic()
        report["task_counts"]=counts
        report["overall_status"]="passed" if counts["failed"]==0 and counts["partial"]==0 else "partial"
        status["active_run"]["completed"]=True
        status["active_run"]["finished_at"]=now_iso()
        write_status(status)
        checkpoint_push("final")
        print(f"Collection complete: {counts}",flush=True)
        return 1 if counts["failed"]>0 or counts["partial"]>0 else 0
    except Exception as exc:
        report["error"]=str(exc)
        print(f"FATAL collection: {exc}",file=sys.stderr,flush=True)
        return 1
    finally:
        report["finished_at"]=now_iso()
        save_json(OUT/"validation-report.json",report)
        write_status(status)
        # On fatal errors, still push the ETF list/status and any completed files.
        checkpoint_push("finally")

if __name__=="__main__": raise SystemExit(run())
