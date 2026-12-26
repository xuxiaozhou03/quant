#!/usr/bin/env python3
"""Write reproducibility metadata for a generated research dataset."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import subprocess
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def git_commit() -> str:
    result = subprocess.run(
        ["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True, check=False
    )
    return result.stdout.strip() if result.returncode == 0 else os.getenv("GITHUB_SHA", "unknown")


def display_path(path: Path) -> str:
    value = path.resolve().as_posix()
    marker = "/.collection-transaction/data/"
    if marker in value:
        return "data/" + value.split(marker, 1)[1]
    try:
        return path.resolve().relative_to(ROOT).as_posix()
    except ValueError:
        return path.as_posix()


def describe_path(raw_path: str) -> dict[str, Any]:
    path = Path(raw_path)
    if not path.is_absolute():
        path = ROOT / path
    if not path.exists():
        raise FileNotFoundError(f"provenance path does not exist: {raw_path}")
    if path.is_file():
        return {
            "path": display_path(path),
            "kind": "file",
            "size_bytes": path.stat().st_size,
            "sha256": sha256_file(path),
        }
    files = sorted(item for item in path.rglob("*") if item.is_file())
    total_bytes = sum(item.stat().st_size for item in files)
    listing = hashlib.sha256()
    for item in files:
        listing.update(item.relative_to(path).as_posix().encode("utf-8"))
        listing.update(b"\0")
        listing.update(str(item.stat().st_size).encode("ascii"))
        listing.update(b"\n")
    return {
        "path": display_path(path),
        "kind": "directory",
        "file_count": len(files),
        "size_bytes": total_bytes,
        "file_listing_sha256": listing.hexdigest(),
    }


def build_record(stage: str, configs: list[str], inputs: list[str], outputs: list[str]) -> dict[str, Any]:
    repository = os.getenv("GITHUB_REPOSITORY")
    run_id = os.getenv("GITHUB_RUN_ID")
    server = os.getenv("GITHUB_SERVER_URL", "https://github.com")
    run_url = f"{server}/{repository}/actions/runs/{run_id}" if repository and run_id else None
    return {
        "schema_version": 1,
        "stage": stage,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "source_commit": git_commit(),
        "data_version": git_commit(),
        "workflow": {
            "repository": repository,
            "run_id": run_id,
            "run_attempt": os.getenv("GITHUB_RUN_ATTEMPT"),
            "run_url": run_url,
        },
        "configs": [
            {"path": display_path(ROOT / item), "sha256": sha256_file(ROOT / item)}
            for item in configs
        ],
        "inputs": [describe_path(item) for item in inputs],
        "outputs": [describe_path(item) for item in outputs],
    }


def write_record(stage: str, output: Path, configs: list[str],
                 inputs: list[str], outputs: list[str]) -> dict[str, Any]:
    record = build_record(stage, configs, inputs, outputs)
    output = output if output.is_absolute() else ROOT / output
    output.parent.mkdir(parents=True, exist_ok=True)
    tmp = output.with_suffix(output.suffix + ".tmp")
    try:
        tmp.write_text(json.dumps(record, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        os.replace(tmp, output)
    finally:
        try:
            tmp.unlink()
        except FileNotFoundError:
            pass
    return record


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--stage", required=True)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--config", action="append", default=[])
    parser.add_argument("--input", action="append", default=[])
    parser.add_argument("--artifact", action="append", default=[])
    args = parser.parse_args()
    record = write_record(args.stage, args.output, args.config, args.input, args.artifact)
    print(json.dumps({
        "status": "success",
        "stage": record["stage"],
        "source_commit": record["source_commit"],
        "config_count": len(record["configs"]),
        "input_count": len(record["inputs"]),
        "output_count": len(record["outputs"]),
    }, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
