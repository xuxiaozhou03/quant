#!/usr/bin/env python3
"""Run the collector with a mandatory validate-before-atomic-replace save hook."""
from __future__ import annotations

import importlib.util
import json
import os
import sys
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPT_DIR))

from data_validation import validate_for_path  # noqa: E402

spec = importlib.util.spec_from_file_location("collector", SCRIPT_DIR / "collect_etf_data.py")
if spec is None or spec.loader is None:
    raise RuntimeError("cannot load collector module")
collector = importlib.util.module_from_spec(spec)
spec.loader.exec_module(collector)


def validated_atomic_save(path: Path, value) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".validated.tmp")
    try:
        encoded = json.dumps(value, ensure_ascii=False, separators=(",", ":"),
                             allow_nan=False) + "\n"
        tmp.write_text(encoded, encoding="utf-8")
        # Validate the exact serialized representation that would be promoted.
        with tmp.open("r", encoding="utf-8") as handle:
            parsed = json.load(handle)
        if path.as_posix().startswith("data/"):
            validate_for_path(path, parsed)
        os.replace(tmp, path)
    finally:
        try:
            tmp.unlink()
        except FileNotFoundError:
            pass


collector.save_json = validated_atomic_save

if __name__ == "__main__":
    raise SystemExit(collector.run())
