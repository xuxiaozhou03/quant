#!/usr/bin/env python3
"""Validate the strategy research hypothesis catalogue."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

PATH = Path("research/hypotheses.json")
ALLOWED_HORIZONS = {1, 5, 20, 60}
REQUIRED_HYPOTHESIS_FIELDS = {
    "id", "name", "category", "predictors", "lag_observations",
    "expected_direction", "rationale", "targets", "baseline_ids",
    "primary_metrics", "minimum_valid_etfs_per_date",
    "support_criteria", "reject_criteria", "caveats",
}


def validate_catalog(catalog: dict[str, Any]) -> None:
    if catalog.get("version") != 1:
        raise ValueError("unsupported hypothesis catalogue version")
    if catalog.get("status") != "research_candidates_not_validated":
        raise ValueError("hypotheses must remain explicitly unvalidated")
    if int(catalog.get("valuation_lag_observations", 0)) < 1:
        raise ValueError("valuation predictors require at least one-observation lag")
    horizons = catalog.get("horizons")
    if not isinstance(horizons, list) or set(horizons) != ALLOWED_HORIZONS or len(horizons) != len(set(horizons)):
        raise ValueError("catalogue horizons must be unique [1, 5, 20, 60]")

    baselines = catalog.get("baselines")
    if not isinstance(baselines, list) or not baselines:
        raise ValueError("at least one baseline is required")
    baseline_ids = [item.get("id") for item in baselines]
    if any(not isinstance(item, str) or not item for item in baseline_ids) or len(baseline_ids) != len(set(baseline_ids)):
        raise ValueError("baseline IDs must be non-empty and unique")

    hypotheses = catalog.get("hypotheses")
    if not isinstance(hypotheses, list) or not hypotheses:
        raise ValueError("at least one hypothesis is required")
    ids = []
    for hypothesis in hypotheses:
        missing = REQUIRED_HYPOTHESIS_FIELDS - set(hypothesis)
        if missing:
            raise ValueError(f"hypothesis missing fields: {sorted(missing)}")
        hypothesis_id = hypothesis["id"]
        if not isinstance(hypothesis_id, str) or len(hypothesis_id) != 3 or not hypothesis_id.startswith("H") or not hypothesis_id[1:].isdigit():
            raise ValueError(f"invalid hypothesis ID: {hypothesis_id}")
        ids.append(hypothesis_id)
        if not hypothesis["predictors"] or len(hypothesis["predictors"]) != len(set(hypothesis["predictors"])):
            raise ValueError(f"{hypothesis_id}: predictors must be non-empty and unique")
        if not set(hypothesis["targets"]).issubset(ALLOWED_HORIZONS) or not hypothesis["targets"]:
            raise ValueError(f"{hypothesis_id}: invalid target horizons")
        if not set(hypothesis["baseline_ids"]).issubset(set(baseline_ids)):
            raise ValueError(f"{hypothesis_id}: references unknown baseline")
        if hypothesis["lag_observations"] < 0 or hypothesis["minimum_valid_etfs_per_date"] < 30:
            raise ValueError(f"{hypothesis_id}: invalid lag or minimum sample")
        for field in ("expected_direction", "rationale", "support_criteria", "reject_criteria"):
            if not isinstance(hypothesis[field], str) or not hypothesis[field].strip():
                raise ValueError(f"{hypothesis_id}: {field} must be non-empty")
        if not isinstance(hypothesis["caveats"], list) or not hypothesis["caveats"]:
            raise ValueError(f"{hypothesis_id}: caveats must be documented")
        if hypothesis["category"] == "valuation_conditioning" and hypothesis["lag_observations"] < 1:
            raise ValueError(f"{hypothesis_id}: valuation signal must be lagged")
    if len(ids) != len(set(ids)):
        raise ValueError("hypothesis IDs must be unique")


if __name__ == "__main__":
    catalog = json.loads(PATH.read_text(encoding="utf-8"))
    validate_catalog(catalog)
    print(json.dumps({
        "status": "success",
        "hypothesis_count": len(catalog["hypotheses"]),
        "baseline_count": len(catalog["baselines"]),
        "catalogue_status": catalog["status"],
    }, ensure_ascii=False))
