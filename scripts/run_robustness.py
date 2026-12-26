#!/usr/bin/env python3
"""Run parameter/cost sensitivity and temporal robustness diagnostics."""
from __future__ import annotations

import copy
import json
import math
import statistics
import sys
from pathlib import Path
from typing import Any

from run_backtest import run_backtest, read_compact

DATA = Path("data")
ROBUSTNESS_CONFIG = Path("config/robustness.json")
BASE_CONFIG = Path("config/backtest.json")
OUTPUT = DATA / "robustness"


def sample_std(values: list[float]) -> float | None:
    return statistics.stdev(values) if len(values) >= 2 else None


def metrics(returns: list[float], benchmark_returns: list[float], annualization_days: int) -> dict[str, float | int | None]:
    if not returns:
        return {
            "valid_days": 0, "total_return": None, "annualized_return": None,
            "annualized_volatility": None, "sharpe": None, "max_drawdown": None,
            "benchmark_total_return": None, "excess_total_return": None,
        }
    total_return = math.prod(1 + value for value in returns) - 1
    benchmark_return = math.prod(1 + value for value in benchmark_returns) - 1 if benchmark_returns else None
    annualized_return = (1 + total_return) ** (annualization_days / len(returns)) - 1 if total_return > -1 else None
    daily_std = sample_std(returns)
    annualized_volatility = daily_std * math.sqrt(annualization_days) if daily_std is not None else None
    sharpe = statistics.fmean(returns) / daily_std * math.sqrt(annualization_days) if daily_std and daily_std > 0 else None
    nav = 1.0
    peak = 1.0
    max_drawdown = 0.0
    for value in returns:
        nav *= 1 + value
        peak = max(peak, nav)
        max_drawdown = min(max_drawdown, nav / peak - 1)
    return {
        "valid_days": len(returns),
        "total_return": total_return,
        "annualized_return": annualized_return,
        "annualized_volatility": annualized_volatility,
        "sharpe": sharpe,
        "max_drawdown": max_drawdown,
        "benchmark_total_return": benchmark_return,
        "excess_total_return": total_return - benchmark_return if benchmark_return is not None else None,
    }


def compact(path: Path, dataset: str, fields: list[str], rows: list[list[Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = {"schema_version": 1, "dataset": dataset, "fields": fields, "data": rows}
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(payload, ensure_ascii=False, separators=(",", ":"), allow_nan=False) + "\n", encoding="utf-8")
    tmp.replace(path)


def run_scenarios() -> dict[str, Any]:
    robustness = json.loads(ROBUSTNESS_CONFIG.read_text(encoding="utf-8"))
    base_config = json.loads(BASE_CONFIG.read_text(encoding="utf-8"))
    annualization_days = int(robustness["annualization_days"])
    base_run = json.loads((DATA / "backtests" / robustness["baseline_run_id"] / "daily.json").read_text(encoding="utf-8"))
    common_start_date = base_run["data"][0][base_run["fields"].index("date")]
    scenario_fields = [
        "scenario_id", "holdings_count", "cost_profile", "minimum_history_observations", "commission_rate_per_side",
        "slippage_rate_per_side", "start_date", "end_date", "trading_days", "total_return", "annualized_return",
        "annualized_volatility", "sharpe", "max_drawdown", "benchmark_total_return",
        "excess_total_return", "total_turnover", "total_trades", "total_cost",
    ]
    scenario_rows = []
    for holdings in robustness["parameter_scenarios"]["holdings_counts"]:
        for profile, cost_values in robustness["parameter_scenarios"]["cost_profiles"].items():
            config = copy.deepcopy(base_config)
            scenario_id = f"momentum_top{int(holdings):02d}_monthly_{profile}"
            config["strategy"]["id"] = scenario_id
            config["strategy"]["name"] = f"20日收益排名月度Top{int(holdings)}等权（{profile}成本）"
            config["strategy"]["holdings_count"] = int(holdings)
            config["costs"]["commission_rate_per_side"] = float(cost_values["commission_rate_per_side"])
            config["costs"]["slippage_rate_per_side"] = float(cost_values["slippage_rate_per_side"])
            result = run_backtest(config_override=config, write_detail=False, start_signal_date_override=common_start_date)
            scenario_rows.append([
                scenario_id, holdings, profile,
                0, cost_values["commission_rate_per_side"], cost_values["slippage_rate_per_side"],
                result["start_date"], result["end_date"], result["trading_days"], result["total_return"], result["annualized_return"],
                result["annualized_volatility"], result["sharpe"], result["max_drawdown"],
                result["benchmark_total_return"], result["excess_total_return"],
                result["total_turnover"], result["total_trades"], result["total_cost"],
            ])

    # Sample-set sensitivity: require a minimum ETF history before it can enter the signal cross-section.
    for minimum_history in robustness["parameter_scenarios"]["minimum_history_observations"]:
        if int(minimum_history) == 0:
            continue
        config = copy.deepcopy(base_config)
        scenario_id = f"momentum_top10_monthly_base_minage_{int(minimum_history)}"
        config["strategy"]["id"] = scenario_id
        config["strategy"]["name"] = f"20日收益排名月度Top10等权（历史观察数至少{int(minimum_history)}）"
        config["strategy"]["holdings_count"] = 10
        config["universe"]["minimum_history_observations"] = int(minimum_history)
        result = run_backtest(config_override=config, write_detail=False, start_signal_date_override=common_start_date)
        scenario_rows.append([
            scenario_id, 10, "base", int(minimum_history),
            base_config["costs"]["commission_rate_per_side"], base_config["costs"]["slippage_rate_per_side"],
            result["start_date"], result["end_date"], result["trading_days"], result["total_return"],
            result["annualized_return"], result["annualized_volatility"], result["sharpe"],
            result["max_drawdown"], result["benchmark_total_return"], result["excess_total_return"],
            result["total_turnover"], result["total_trades"], result["total_cost"],
        ])

    daily_fields = base_run["fields"]
    daily_rows = [dict(zip(daily_fields, values)) for values in base_run["data"]]
    periods = []
    for split in robustness["splits"]:
        selected = [row for row in daily_rows if split["start"] <= row["date"] <= split["end"]]
        result = metrics(
            [float(row["daily_return"]) for row in selected],
            [float(row["benchmark_daily_return"]) for row in selected],
            annualization_days,
        )
        periods.append({"period": split["id"], "start": split["start"], "end": split["end"], **result})

    market_obj = json.loads((DATA / "analysis" / "market" / "daily.json").read_text(encoding="utf-8"))
    market_state_by_date = {
        dict(zip(market_obj["fields"], row))["date"]: dict(zip(market_obj["fields"], row)).get("market_state")
        for row in market_obj["data"]
    }
    state_groups: dict[str, list[dict[str, Any]]] = {}
    year_groups: dict[str, list[dict[str, Any]]] = {}
    for row in daily_rows:
        state = market_state_by_date.get(row["date"])
        if state and state != "insufficient":
            state_groups.setdefault(state, []).append(row)
        year_groups.setdefault(row["date"][:4], []).append(row)

    state_fields = [
        "market_state", "valid_days", "mean_daily_return", "mean_daily_benchmark_return",
        "mean_daily_excess", "daily_return_volatility", "positive_day_ratio",
    ]
    state_rows = []
    for state, rows in sorted(state_groups.items()):
        returns = [float(row["daily_return"]) for row in rows]
        benchmark_returns = [float(row["benchmark_daily_return"]) for row in rows]
        daily_std = sample_std(returns)
        state_rows.append([
            state, len(rows), statistics.fmean(returns), statistics.fmean(benchmark_returns),
            statistics.fmean(returns) - statistics.fmean(benchmark_returns),
            daily_std, sum(value > 0 for value in returns) / len(returns),
        ])

    year_fields = [
        "year", "valid_days", "total_return", "annualized_volatility",
        "sharpe", "max_drawdown", "benchmark_total_return", "excess_total_return",
    ]
    year_rows = []
    for year, rows in sorted(year_groups.items()):
        result = metrics(
            [float(row["daily_return"]) for row in rows],
            [float(row["benchmark_daily_return"]) for row in rows],
            annualization_days,
        )
        year_rows.append([year, result["valid_days"], result["total_return"], result["annualized_volatility"],
                          result["sharpe"], result["max_drawdown"], result["benchmark_total_return"], result["excess_total_return"]])

    rolling_fields = [
        "start_date", "end_date", "window_observations", "valid_days", "total_return",
        "annualized_return", "annualized_volatility", "sharpe", "max_drawdown",
        "benchmark_total_return", "excess_total_return",
    ]
    rolling_rows = []
    window_size = int(robustness["rolling_window_days"])
    step_size = int(robustness["rolling_step_days"])
    for start in range(0, max(0, len(daily_rows) - window_size + 1), step_size):
        window = daily_rows[start:start + window_size]
        if len(window) != window_size:
            continue
        result = metrics(
            [float(row["daily_return"]) for row in window[1:]],
            [float(row["benchmark_daily_return"]) for row in window[1:]],
            annualization_days,
        )
        rolling_rows.append([
            window[0]["date"], window[-1]["date"], window_size,
            result["valid_days"], result["total_return"], result["annualized_return"],
            result["annualized_volatility"], result["sharpe"], result["max_drawdown"],
            result["benchmark_total_return"], result["excess_total_return"],
        ])

    OUTPUT.mkdir(parents=True, exist_ok=True)
    compact(OUTPUT / "scenarios.json", "robustness_scenarios", scenario_fields, scenario_rows)
    compact(OUTPUT / "periods.json", "robustness_periods",
            ["period", "start", "end", "valid_days", "total_return", "annualized_return",
             "annualized_volatility", "sharpe", "max_drawdown", "benchmark_total_return", "excess_total_return"],
            [[row.get(field) for field in ["period", "start", "end", "valid_days", "total_return", "annualized_return",
                                           "annualized_volatility", "sharpe", "max_drawdown", "benchmark_total_return",
                                           "excess_total_return"]] for row in periods])
    compact(OUTPUT / "market_states.json", "robustness_market_states", state_fields, state_rows)
    compact(OUTPUT / "calendar_years.json", "robustness_calendar_years", year_fields, year_rows)
    compact(OUTPUT / "rolling_windows.json", "robustness_rolling_windows", rolling_fields, rolling_rows)
    definitions = {
        "version": 1,
        "status": "robustness_diagnostic_not_strategy_validation",
        "configuration": robustness,
        "scenario_count": len(scenario_rows),
        "period_count": len(periods),
        "market_state_count": len(state_rows),
        "calendar_year_count": len(year_rows),
        "rolling_window_count": len(rolling_rows),
        "rolling_window_days": window_size,
        "rolling_step_days": step_size,
        "out_of_sample_interpretation": robustness["out_of_sample_interpretation"],
        "limitations": [
            "The final temporal holdout is not pristine because stage-4 exploratory research examined the full historical period.",
            "All scenarios retain the current filtered ETF universe and historical membership bias.",
            "The equal-weight benchmark is descriptive and has no transaction costs.",
            "No market impact, order-book, limit-up/limit-down or broker-specific fee model is included.",
            "Calendar-year and market-state groups are descriptive, not a true re-optimized walk-forward process.",
        ],
    }
    (OUTPUT / "definitions.json").write_text(json.dumps(definitions, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return {
        "scenarios": len(scenario_rows),
        "periods": len(periods),
        "market_states": len(state_rows),
        "calendar_years": len(year_rows),
        "rolling_windows": len(rolling_rows),
    }


if __name__ == "__main__":
    try:
        print(json.dumps({"status": "success", **run_scenarios()}, ensure_ascii=False))
    except Exception as exc:
        print(f"Robustness run failed: {exc}", file=sys.stderr)
        raise SystemExit(1)
