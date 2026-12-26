#!/usr/bin/env python3
"""Run ETF collection transactionally; promote all datasets only on full success."""
from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPT_DIR))

from collection_transaction import run_transaction  # noqa: E402

spec = importlib.util.spec_from_file_location("collector", SCRIPT_DIR / "collect_etf_data.py")
if spec is None or spec.loader is None:
    raise RuntimeError("cannot load collector module")
collector = importlib.util.module_from_spec(spec)
spec.loader.exec_module(collector)

if __name__ == "__main__":
    raise SystemExit(run_transaction(collector))
