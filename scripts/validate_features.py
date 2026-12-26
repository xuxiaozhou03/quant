#!/usr/bin/env python3
"""Validate generated feature datasets before committing them."""
from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any

ROOT = Path("data/features")


def validate_file(path: Path) -> int:
    obj = json.loads(path.read_text(encoding="utf-8"))
    fields, rows = obj.get("fields"), obj.get("data")
    if not isinstance(fields, list) or not isinstance(rows, list):
        raise ValueError(f"{path}: fields/data must be arrays")
    if not fields or fields[0] != "date" or len(fields) != len(set(fields)):
        raise ValueError(f"{path}: invalid or duplicate fields")
    previous = None
    for i, row in enumerate(rows):
        if not isinstance(row, list) or len(row) != len(fields):
            raise ValueError(f"{path}: row {i} width mismatch")
        day = row[0]
        if not isinstance(day, str) or len(day) != 10:
            raise ValueError(f"{path}: row {i} invalid date")
        if previous is not None and day <= previous:
            raise ValueError(f"{path}: dates are not strictly increasing")
        previous = day
        for field, value in zip(fields[1:], row[1:]):
            if value is None:
                continue
            if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(float(value)):
                raise ValueError(f"{path}: {field} row {i} is not finite numeric/null")
            if field.endswith("_rank") and (int(value) != value or value < 1):
                raise ValueError(f"{path}: {field} row {i} is not a positive integer rank")
            if field.endswith("_percentile") and not 0 <= value <= 100:
                raise ValueError(f"{path}: {field} row {i} percentile outside 0..100")
    return len(rows)


def validate_all(root: Path = ROOT) -> dict[str, int]:
    counts = {"etf_files": 0, "index_files": 0, "rows": 0}
    for group in ("etf", "index"):
        folder = root / group
        if not folder.exists():
            continue
        for path in sorted(folder.glob("*.json")):
            counts[f"{group}_files"] += 1
            counts["rows"] += validate_file(path)
    if counts["etf_files"] == 0:
        raise ValueError("no ETF feature files generated")
    return counts


if __name__ == "__main__":
    print(json.dumps(validate_all(), ensure_ascii=False))
