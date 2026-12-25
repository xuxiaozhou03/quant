#!/usr/bin/env python3
"""Pre-write validation for ETF datasets. Raises ValueError on unsafe payloads."""
from __future__ import annotations

import math
from datetime import date
from pathlib import Path
from typing import Any

ETF_FIELDS = ["code", "name", "scale", "index_name", "index_code", "premium_rate_pct"]
KLINE_FIELDS = ["date", "open", "high", "low", "close", "volume", "amount", "change", "change_pct"]
VALUATION_FIELDS = ["date", "value", "historical_percentile"]


def _fail(message: str) -> None:
    raise ValueError(f"data quality check failed: {message}")


def _finite(value: Any, label: str, *, nullable: bool = False) -> float | None:
    if value is None and nullable:
        return None
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        _fail(f"{label} must be numeric" + (" or null" if nullable else ""))
    result = float(value)
    if not math.isfinite(result):
        _fail(f"{label} must be finite")
    return result


def _valid_date(value: Any, label: str) -> str:
    if not isinstance(value, str):
        _fail(f"{label} must be an ISO date string")
    try:
        parsed = date.fromisoformat(value)
    except ValueError:
        _fail(f"{label} is not a valid ISO date: {value!r}")
    if parsed.isoformat() != value:
        _fail(f"{label} must use YYYY-MM-DD format")
    return value


def validate_etf_list(payload: dict[str, Any]) -> None:
    if not isinstance(payload, dict) or payload.get("fields") != ETF_FIELDS:
        _fail("ETF list fields do not match the required schema")
    rows = payload.get("data")
    if not isinstance(rows, list) or not rows:
        _fail("ETF list data must be a non-empty array")
    codes, indexes = set(), set()
    previous_scale = float("inf")
    for i, row in enumerate(rows):
        if not isinstance(row, list) or len(row) != len(ETF_FIELDS):
            _fail(f"ETF row {i} has an invalid column count")
        code, name, scale, index_name, index_code, premium = row
        if not isinstance(code, str) or not code.strip() or code in codes:
            _fail(f"ETF row {i} has an empty or duplicate code")
        if not isinstance(name, str) or not name.strip():
            _fail(f"ETF {code} has no name")
        scale_value = _finite(scale, f"ETF {code} scale")
        if scale_value <= 30_000_000:
            _fail(f"ETF {code} does not meet the 30m scale threshold")
        if scale_value > previous_scale:
            _fail("ETF list is not sorted by scale descending")
        if not isinstance(index_name, str) or not index_name.strip() or "债" in index_name:
            _fail(f"ETF {code} has an invalid/bond index name")
        if not isinstance(index_code, str) or not index_code.strip() or index_code in indexes:
            _fail(f"ETF {code} has an empty or duplicate index code")
        _finite(premium, f"ETF {code} premium_rate_pct", nullable=True)
        codes.add(code)
        indexes.add(index_code)
        previous_scale = scale_value


def validate_kline(payload: dict[str, Any], expected_code: str | None = None) -> None:
    if not isinstance(payload, dict):
        _fail("K-line payload must be an object")
    code = payload.get("code")
    if not isinstance(code, str) or not code.strip() or (expected_code and code != expected_code):
        _fail("K-line code does not match its file")
    if payload.get("adjustment") != "前复权" or payload.get("fields") != KLINE_FIELDS:
        _fail(f"K-line {code} has an unexpected adjustment or field schema")
    rows = payload.get("data")
    if not isinstance(rows, list) or not rows:
        _fail(f"K-line {code} data must be a non-empty array")
    previous = None
    for i, row in enumerate(rows):
        if not isinstance(row, list) or len(row) != len(KLINE_FIELDS):
            _fail(f"K-line {code} row {i} has an invalid column count")
        day = _valid_date(row[0], f"K-line {code} row {i} date")
        if previous is not None and day <= previous:
            _fail(f"K-line {code} dates are not strictly increasing at {day}")
        previous = day
        values = [_finite(row[j], f"K-line {code} row {i} {KLINE_FIELDS[j]}") for j in range(1, 9)]
        open_, high, low, close, volume, amount = values[:6]
        if low > high or not (low <= open_ <= high) or not (low <= close <= high):
            _fail(f"K-line {code} row {i} has inconsistent OHLC values")
        if volume < 0 or amount < 0:
            _fail(f"K-line {code} row {i} has negative volume/amount")


def validate_valuation(payload: dict[str, Any], expected_code: str | None = None,
                       expected_kind: str | None = None) -> None:
    if not isinstance(payload, dict):
        _fail("valuation payload must be an object")
    index_code, kind = payload.get("index_code"), payload.get("valuation_type")
    if not isinstance(index_code, str) or not index_code.strip() or (expected_code and index_code != expected_code):
        _fail("valuation index_code does not match its directory")
    if kind not in ("PE", "PB", "PS") or (expected_kind and kind != expected_kind):
        _fail("valuation type does not match its filename")
    if payload.get("fields") != VALUATION_FIELDS:
        _fail(f"{index_code} {kind} has an unexpected field schema")
    rows = payload.get("data")
    if not isinstance(rows, list) or not rows:
        _fail(f"{index_code} {kind} data must be a non-empty array")
    previous = None
    for i, row in enumerate(rows):
        if not isinstance(row, list) or len(row) != len(VALUATION_FIELDS):
            _fail(f"{index_code} {kind} row {i} has an invalid column count")
        day = _valid_date(row[0], f"{index_code} {kind} row {i} date")
        if previous is not None and day <= previous:
            _fail(f"{index_code} {kind} dates are not strictly increasing at {day}")
        previous = day
        _finite(row[1], f"{index_code} {kind} row {i} value")
        percentile = _finite(row[2], f"{index_code} {kind} row {i} historical_percentile", nullable=True)
        if percentile is not None and not 0 <= percentile <= 100:
            _fail(f"{index_code} {kind} row {i} percentile is outside 0..100")


def validate_for_path(path: Path, payload: dict[str, Any]) -> None:
    parts = path.as_posix().split("/")
    if parts[:2] == ["data", "etf"] and path.name == "list.json":
        validate_etf_list(payload)
    elif parts[:2] == ["data", "klines"] and path.suffix == ".json":
        validate_kline(payload, path.stem)
    elif parts[:2] == ["data", "valuation"] and path.suffix == ".json":
        if len(parts) != 4:
            _fail(f"unexpected valuation path: {path}")
        validate_valuation(payload, parts[2], path.stem)
