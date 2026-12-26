#!/usr/bin/env python3
"""Transactional promotion for ETF collection: publish the whole run or none of its data."""
from __future__ import annotations

import json
import os
import shutil
from pathlib import Path
from typing import Any

from data_validation import validate_etf_list, validate_kline, validate_valuation, validate_for_path
from write_provenance import write_record


def _read_json(path: Path, default: Any) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (FileNotFoundError, json.JSONDecodeError, OSError):
        return default


def _atomic_json(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".transaction.tmp")
    try:
        tmp.write_text(
            json.dumps(value, ensure_ascii=False, separators=(",", ":"), allow_nan=False) + "\n",
            encoding="utf-8",
        )
        os.replace(tmp, path)
    finally:
        try:
            tmp.unlink()
        except FileNotFoundError:
            pass


def _link_or_copy(source: str, destination: str) -> str:
    try:
        os.link(source, destination)
    except OSError:
        shutil.copy2(source, destination)
    return destination


def _recover_interrupted_promotion(data_dir: Path, backup_dir: Path) -> None:
    if not data_dir.exists() and backup_dir.exists():
        os.replace(backup_dir, data_dir)
    elif data_dir.exists() and backup_dir.exists():
        shutil.rmtree(backup_dir, ignore_errors=True)


def _validate_stage(stage_data: Path) -> None:
    etf_path = stage_data / "etf" / "list.json"
    etf_payload = json.loads(etf_path.read_text(encoding="utf-8"))
    validate_etf_list(etf_payload)
    fields = etf_payload["fields"]
    code_index = fields.index("code")
    index_index = fields.index("index_code")
    codes, indexes = [], set()
    for row in etf_payload["data"]:
        code = row[code_index]
        index_code = row[index_index]
        codes.append(code)
        indexes.add(index_code)
        kline_path = stage_data / "klines" / f"{code}.json"
        if not kline_path.is_file():
            raise ValueError(f"collection transaction missing K-line file: {code}")
        validate_kline(json.loads(kline_path.read_text(encoding="utf-8")), code)
    valuation_root = stage_data / "valuation"
    if valuation_root.is_dir():
        for index_code in indexes:
            for kind in ("PE", "PB", "PS"):
                path = valuation_root / index_code / f"{kind}.json"
                if path.is_file():
                    validate_valuation(
                        json.loads(path.read_text(encoding="utf-8")),
                        expected_code=index_code,
                        expected_kind=kind,
                    )


def _reconcile_failed_status(data_dir: Path, stage_data: Path, force: bool) -> None:
    previous = _read_json(data_dir / "status.json", {"version": 1, "tasks": {}})
    staged = _read_json(stage_data / "status.json", previous)
    old_tasks = previous.get("tasks", {}) if isinstance(previous, dict) else {}
    new_tasks = staged.get("tasks", {}) if isinstance(staged, dict) else {}
    reconciled = dict(staged) if isinstance(staged, dict) else dict(previous)
    reconciled_tasks = {}
    if force:
        # A failed force run promoted no datasets; do not let its temporary successes
        # cause the next force run to skip downloads that were discarded.
        for key, task in new_tasks.items():
            reconciled_tasks[key] = {
                **task,
                "status": "pending",
                "attempts": 0,
                "next_retry_at": None,
                "last_error": None,
            }
        reconciled.setdefault("active_run", {})["completed"] = False
    else:
        for key, task in new_tasks.items():
            state = task.get("status")
            if state in ("failed", "partial"):
                reconciled_tasks[key] = task
            elif key in old_tasks:
                # A successful staged file was discarded, so retain its previous
                # persisted state rather than claiming the new file was committed.
                reconciled_tasks[key] = old_tasks[key]
            else:
                reconciled_tasks[key] = {
                    **task,
                    "status": "pending",
                    "attempts": 0,
                    "next_retry_at": None,
                    "last_error": None,
                }
        for key, task in old_tasks.items():
            reconciled_tasks.setdefault(key, task)
        reconciled.setdefault("active_run", {})["completed"] = True
    reconciled["tasks"] = reconciled_tasks
    reconciled["last_transaction"] = {
        "status": "failed",
        "datasets_promoted": False,
    }
    _atomic_json(data_dir / "status.json", reconciled)


def _promote_directory(stage_data: Path, data_dir: Path, backup_dir: Path) -> None:
    if backup_dir.exists():
        shutil.rmtree(backup_dir)
    moved_old = False
    if data_dir.exists():
        os.replace(data_dir, backup_dir)
        moved_old = True
    try:
        os.replace(stage_data, data_dir)
    except Exception:
        if moved_old and backup_dir.exists() and not data_dir.exists():
            os.replace(backup_dir, data_dir)
        raise
    if backup_dir.exists():
        shutil.rmtree(backup_dir, ignore_errors=True)


def run_transaction(collector, *, data_dir: Path | None = None, output_dir: Path | None = None) -> int:
    root = Path.cwd()
    data_dir = (data_dir or root / "data").resolve()
    output_dir = (output_dir or root / "output").resolve()
    transaction_root = output_dir / ".collection-transaction"
    stage_data = transaction_root / "data"
    backup_dir = output_dir / ".collection-backup-data"
    force = os.getenv("FORCE", "false").strip().lower() in ("1", "true", "yes", "on")

    _recover_interrupted_promotion(data_dir, backup_dir)
    if transaction_root.exists():
        shutil.rmtree(transaction_root)
    transaction_root.mkdir(parents=True, exist_ok=True)
    if data_dir.exists():
        shutil.copytree(data_dir, stage_data, copy_function=_link_or_copy)
    else:
        stage_data.mkdir(parents=True)

    collector.DATA = stage_data
    collector.OUT = output_dir
    collector.STATUS_PATH = stage_data / "status.json"

    def validated_atomic_save(path: Path, value: Any) -> None:
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(path.suffix + ".validated.tmp")
        try:
            tmp.write_text(
                json.dumps(value, ensure_ascii=False, separators=(",", ":"), allow_nan=False) + "\n",
                encoding="utf-8",
            )
            parsed = json.loads(tmp.read_text(encoding="utf-8"))
            try:
                relative = path.relative_to(stage_data)
            except ValueError:
                relative = None
            if relative is not None:
                validate_for_path(Path("data") / relative, parsed)
            os.replace(tmp, path)
        finally:
            try:
                tmp.unlink()
            except FileNotFoundError:
                pass

    collector.save_json = validated_atomic_save
    # Collection checkpoints must never commit staged/partial datasets.
    collector.checkpoint_push = lambda reason: None

    exit_code = 1
    try:
        exit_code = int(collector.run())
        report = _read_json(output_dir / "validation-report.json", {})
        passed = exit_code == 0 and report.get("overall_status") == "passed"
        if passed:
            _validate_stage(stage_data)
            collection_outputs = [
                str(stage_data / "etf" / "list.json"),
                str(stage_data / "klines"),
            ]
            if (stage_data / "valuation").is_dir():
                collection_outputs.append(str(stage_data / "valuation"))
            write_record(
                "collection",
                stage_data / "provenance" / "collection.json",
                [],
                [],
                collection_outputs,
            )
            _promote_directory(stage_data, data_dir, backup_dir)
            print("Collection transaction committed: all datasets validated and promoted.", flush=True)
            return 0
        _reconcile_failed_status(data_dir, stage_data, force)
        print("Collection transaction rolled back: no staged dataset was promoted.", flush=True)
        return exit_code or 1
    except Exception as exc:
        try:
            _reconcile_failed_status(data_dir, stage_data, force)
        except Exception as status_exc:
            print(f"WARNING unable to persist failed collection status: {status_exc}", flush=True)
        print(f"Collection transaction failed and was rolled back: {exc}", flush=True)
        return 1
    finally:
        if transaction_root.exists():
            shutil.rmtree(transaction_root, ignore_errors=True)
