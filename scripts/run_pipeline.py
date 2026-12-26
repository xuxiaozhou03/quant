#!/usr/bin/env python3
"""Unified local entry point for the approved ETF research pipeline.

Without --execute this prints a plan only. It never commits generated files.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_CONFIG = ROOT / "config" / "pipeline.json"


def load_config(path: Path = DEFAULT_CONFIG) -> dict[str, Any]:
    config = json.loads(path.read_text(encoding="utf-8"))
    if config.get("schema_version") != 1:
        raise ValueError("unsupported pipeline config schema_version")
    order = config.get("stage_order")
    stages = config.get("stages")
    if not isinstance(order, list) or not isinstance(stages, dict) or set(order) != set(stages):
        raise ValueError("pipeline stage_order and stages must contain the same stage IDs")
    for stage_id in order:
        stage = stages[stage_id]
        if not isinstance(stage.get("commands"), list) or not stage["commands"]:
            raise ValueError(f"{stage_id}: commands must be a non-empty list")
        for dependency in stage.get("depends_on", []):
            if dependency not in stages or order.index(dependency) >= order.index(stage_id):
                raise ValueError(f"{stage_id}: dependency {dependency!r} is missing or out of order")
    return config


def select_stages(config: dict[str, Any], start: str, end: str) -> list[str]:
    order = config["stage_order"]
    if start not in order or end not in order:
        raise ValueError(f"unknown stage range: {start}..{end}")
    left, right = order.index(start), order.index(end)
    if left > right:
        raise ValueError(f"start stage {start!r} must not follow end stage {end!r}")
    return order[left:right + 1]


def git_commit() -> str:
    result = subprocess.run(
        ["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True, check=False
    )
    return result.stdout.strip() if result.returncode == 0 else "unknown"


def display_path(path: Path) -> str:
    try:
        return path.resolve().relative_to(ROOT).as_posix()
    except ValueError:
        return path.resolve().as_posix()


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def check_required_outputs(stage_id: str, stage: dict[str, Any]) -> None:
    missing = [item for item in stage.get("required_outputs", []) if not (ROOT / item).exists()]
    if missing:
        raise FileNotFoundError(f"{stage_id}: required input paths are missing: {', '.join(missing)}")


def execute(config: dict[str, Any], selected: list[str], *, force: bool = False,
            skip_tests: bool = False, config_path: Path = DEFAULT_CONFIG) -> dict[str, Any]:
    started = datetime.now(timezone.utc).isoformat()
    commit = git_commit()
    run_id = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    record: dict[str, Any] = {
        "schema_version": 1,
        "run_id": run_id,
        "started_at": started,
        "code_commit": commit,
        "pipeline_config": {
            "path": display_path(config_path),
            "sha256": sha256_file(config_path),
        },
        "selected_stages": selected,
        "status": "running",
        "tests": None,
        "stages": [],
    }
    env = os.environ.copy()
    if force:
        env["FORCE"] = "true"

    try:
        if not skip_tests:
            test_commands = config.get("tests", [])
            for command in test_commands:
                print("$ " + " ".join(command), flush=True)
                result = subprocess.run(command, cwd=ROOT, env=env, check=False)
                record["tests"] = {"command": command, "return_code": result.returncode}
                if result.returncode:
                    raise RuntimeError(f"test command failed with exit code {result.returncode}")
        else:
            record["tests"] = {"skipped": True}

        for stage_id in selected:
            stage = config["stages"][stage_id]
            check_required_outputs(stage_id, stage)
            stage_record = {
                "stage": stage_id,
                "started_at": datetime.now(timezone.utc).isoformat(),
                "configs": {},
                "commands": [],
            }
            for relative in stage.get("configs", []):
                path = ROOT / relative
                if not path.is_file():
                    raise FileNotFoundError(f"{stage_id}: config file missing: {relative}")
                stage_record["configs"][relative] = sha256_file(path)
            print(f"\n## {stage_id}: {stage.get('description', '')}", flush=True)
            for command in stage["commands"]:
                actual = list(command)
                if stage_id == "web" and actual[:2] == ["python", "scripts/build_web_data.py"]:
                    actual.extend(["--commit", commit])
                print("$ " + " ".join(actual), flush=True)
                try:
                    result = subprocess.run(
                        actual,
                        cwd=ROOT,
                        env=env,
                        check=False,
                        timeout=int(stage.get("timeout_minutes", 60)) * 60,
                    )
                except subprocess.TimeoutExpired:
                    stage_record["commands"].append({
                        "command": actual,
                        "return_code": None,
                        "timed_out": True,
                    })
                    stage_record["status"] = "failed"
                    stage_record["error"] = f"command timed out after {stage.get('timeout_minutes', 60)} minutes"
                    stage_record["finished_at"] = datetime.now(timezone.utc).isoformat()
                    record["stages"].append(stage_record)
                    raise RuntimeError(f"{stage_id} timed out: {' '.join(actual)}")
                stage_record["commands"].append({
                    "command": actual,
                    "return_code": result.returncode,
                })
                if result.returncode:
                    stage_record["status"] = "failed"
                    stage_record["error"] = f"command exited with {result.returncode}"
                    stage_record["finished_at"] = datetime.now(timezone.utc).isoformat()
                    record["stages"].append(stage_record)
                    raise RuntimeError(f"{stage_id} failed: {' '.join(actual)}")
            stage_record["status"] = "success"
            stage_record["finished_at"] = datetime.now(timezone.utc).isoformat()
            record["stages"].append(stage_record)
        record["status"] = "success"
    except KeyboardInterrupt:
        record["status"] = "cancelled"
        record["error"] = "interrupted by user"
    except Exception as exc:
        record["status"] = "failed"
        record["error"] = str(exc)
    finally:
        record["finished_at"] = datetime.now(timezone.utc).isoformat()
        log_dir = ROOT / "output" / "pipeline-runs"
        log_dir.mkdir(parents=True, exist_ok=True)
        log_path = log_dir / f"{run_id}.json"
        record["log_path"] = str(log_path.relative_to(ROOT))
        log_path.write_text(json.dumps(record, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print("\nPipeline " + record["status"] + f"; log: {record['log_path']}", flush=True)
    return record


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, default=DEFAULT_CONFIG)
    parser.add_argument("--from-stage", dest="start_stage")
    parser.add_argument("--to-stage", dest="end_stage")
    parser.add_argument("--execute", action="store_true", help="execute commands; otherwise print plan only")
    parser.add_argument("--force", action="store_true", help="force full collection when collection stage is selected")
    parser.add_argument("--skip-tests", action="store_true", help="skip the full unittest suite")
    args = parser.parse_args()

    try:
        config = load_config(args.config)
        defaults = config["default_range"]
        start = args.start_stage or defaults["from_stage"]
        end = args.end_stage or defaults["to_stage"]
        selected = select_stages(config, start, end)
        if args.force and "collection" not in selected:
            raise ValueError("--force requires the collection stage to be selected")
        if not args.execute:
            print("Pipeline plan only (add --execute to run):")
            if not args.skip_tests:
                for command in config.get("tests", []):
                    print("  TEST: " + " ".join(command))
            for stage_id in selected:
                stage = config["stages"][stage_id]
                print(f"  {stage_id}: {stage.get('description', '')}")
                for command in stage["commands"]:
                    print("    $ " + " ".join(command))
            return 0
        record = execute(config, selected, force=args.force, skip_tests=args.skip_tests, config_path=args.config)
        return 0 if record["status"] == "success" else 1
    except Exception as exc:
        print(f"Pipeline configuration error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
