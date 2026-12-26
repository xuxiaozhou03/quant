#!/usr/bin/env python3
"""Run portfolio weighting and drawdown-control comparisons."""
from __future__ import annotations

import json
import math
import statistics
import sys
from bisect import bisect_right
from itertools import combinations
from pathlib import Path
from typing import Any

from run_backtest import DATA, read_compact, run_backtest

PORTFOLIO_CONFIG = Path("config/portfolio.json")
BASE_CONFIG = Path("config/backtest.json")
OUTPUT = DATA / "portfolio"


def pearson(xs: list[float], ys: list[float]) -> float | None:
    if len(xs) < 2 or len(xs) != len(ys):
        return None
    mx, my = statistics.fmean(xs), statistics.fmean(ys)
    dx = [value - mx for value in xs]
    dy = [value - my for value in ys]
    denom = math.sqrt(sum(value * value for value in dx) * sum(value * value for value in dy))
    return sum(a * b for a, b in zip(dx, dy)) / denom if denom > 0 else None


def load_return_series() -> tuple[dict[str, dict[str, float]], dict[str, list[str]]]:
    _, etfs = read_compact(DATA / "etf" / "list.json")
    returns: dict[str, dict[str, float]] = {}
    dates_by_code: dict[str, list[str]] = {}
    for etf in etfs:
        code = str(etf["code"])
        path = DATA / "klines" / f"{code}.json"
        if not path.is_file():
            continue
        _, rows = read_compact(path)
        rows.sort(key=lambda row: row["date"])
        series: dict[str, float] = {}
        previous_close = None
        for row in rows:
            close = row.get("close")
            if isinstance(close, (int, float)) and not isinstance(close, bool) and math.isfinite(float(close)) and close > 0:
                if previous_close is not None:
                    series[row["date"]] = float(close) / previous_close - 1
                previous_close = float(close)
        returns[code] = series
        dates_by_code[code] = sorted(series)
    return returns, dates_by_code


def pairwise_correlation(
    codes: list[str],
    date: str,
    returns: dict[str, dict[str, float]],
    dates_by_code: dict[str, list[str]],
    lookback: int,
) -> tuple[float | None, int]:
    correlations = []
    for left, right in combinations(sorted(set(codes)), 2):
        left_dates = dates_by_code.get(left, [])
        right_dates = dates_by_code.get(right, [])
        i = bisect_right(left_dates, date) - 1
        j = bisect_right(right_dates, date) - 1
        common = []
        while i >= 0 and j >= 0 and len(common) < lookback:
            if left_dates[i] == right_dates[j]:
                common.append(left_dates[i])
                i -= 1
                j -= 1
            elif left_dates[i] > right_dates[j]:
                i -= 1
            else:
                j -= 1
        if len(common) < 30:
            continue
        common.reverse()
        corr = pearson(
            [returns[left][day] for day in common],
            [returns[right][day] for day in common],
        )
        if corr is not None:
            correlations.append(corr)
    return (statistics.fmean(correlations), len(correlations)) if correlations else (None, 0)


def compact(path: Path, dataset: str, fields: list[str], rows: list[list[Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = {"schema_version": 1, "dataset": dataset, "fields": fields, "data": rows}
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(payload, ensure_ascii=False, separators=(",", ":"), allow_nan=False) + "\n", encoding="utf-8")
    tmp.replace(path)


def run_portfolio_scenarios() -> dict[str, Any]:
    portfolio = json.loads(PORTFOLIO_CONFIG.read_text(encoding="utf-8"))
    base_config = json.loads(BASE_CONFIG.read_text(encoding="utf-8"))
    _, base_daily = read_compact(DATA / "backtests" / portfolio["baseline_run_id"] / "daily.json")
    common_start_date = base_daily[0]["date"]
    returns, dates_by_code = load_return_series()
    scenario_fields = [
        "scenario_id", "weighting", "risk_measure", "volatility_target_annualized", "drawdown_guard",
        "cost_profile", "commission_rate_per_side", "slippage_rate_per_side", "max_turnover_per_rebalance", "holdings_count",
        "max_position_weight", "total_return", "annualized_return", "annualized_volatility",
        "sharpe", "max_drawdown", "benchmark_total_return", "excess_total_return",
        "total_turnover", "total_trades", "total_cost", "average_gross_exposure",
        "average_cash_weight", "average_hhi", "average_top1_weight", "average_top3_weight",
        "max_position_weight_observed", "average_pairwise_correlation", "average_valid_correlation_pairs",
    ]
    scenario_rows = []
    correlation_fields = ["scenario_id", "date", "holding_count", "valid_pair_count", "average_pairwise_correlation"]
    correlation_rows = []
    period_fields = ["scenario_id", "period", "start", "end", "valid_days", "total_return", "annualized_return", "annualized_volatility", "sharpe", "max_drawdown", "benchmark_total_return", "excess_total_return"]
    period_rows = []
    for scenario in portfolio["scenarios"]:
        config = json.loads(json.dumps(base_config))
        strategy = config["strategy"]
        strategy["id"] = scenario["id"]
        strategy["name"] = scenario["id"]
        strategy["holdings_count"] = int(portfolio["holdings_count"])
        strategy["weighting"] = scenario["weighting"]
        strategy["risk_measure"] = scenario.get("risk_measure")
        strategy["volatility_target_annualized"] = scenario.get("volatility_target_annualized")
        strategy["risk_lookback_observations"] = int(portfolio["evaluation"]["correlation_lookback_observations"])
        strategy["max_position_weight"] = float(portfolio["max_position_weight"])
        strategy["max_turnover_per_rebalance"] = scenario.get("max_turnover_per_rebalance")
        cost_profile = scenario.get("cost_profile", "base")
        config["costs"]["commission_rate_per_side"] = float(portfolio["cost_profiles"][cost_profile]["commission_rate_per_side"])
        config["costs"]["slippage_rate_per_side"] = float(portfolio["cost_profiles"][cost_profile]["slippage_rate_per_side"])
        risk_rules = scenario.get("drawdown_guard", [])
        config["risk_controls"] = {
            "enabled": bool(risk_rules),
            "max_gross_exposure": float(portfolio["max_gross_exposure"]),
            "drawdown_rules": risk_rules,
        }
        result = run_backtest(
            config_override=config,
            write_detail=True,
            start_signal_date_override=common_start_date,
        )
        _, holdings = read_compact(DATA / "backtests" / scenario["id"] / "holdings.json")
        _, trades = read_compact(DATA / "backtests" / scenario["id"] / "trades.json")
        _, daily_rows = read_compact(DATA / "backtests" / scenario["id"] / "daily.json")
        for split in portfolio["splits"]:
            selected = [row for row in daily_rows if split["start"] <= row["date"] <= split["end"]]
            period_returns = [float(row["daily_return"]) for row in selected]
            benchmark_returns = [float(row["benchmark_daily_return"]) for row in selected]
            total = math.prod(1 + value for value in period_returns) - 1 if period_returns else None
            benchmark_total = math.prod(1 + value for value in benchmark_returns) - 1 if benchmark_returns else None
            daily_std = statistics.stdev(period_returns) if len(period_returns) >= 2 else None
            annualized = (1 + total) ** (252 / len(period_returns)) - 1 if total is not None and total > -1 else None
            annualized_vol = daily_std * math.sqrt(252) if daily_std is not None else None
            sharpe = statistics.fmean(period_returns) / daily_std * math.sqrt(252) if daily_std and daily_std > 0 else None
            nav = peak = 1.0
            max_dd = 0.0
            for value in period_returns:
                nav *= 1 + value
                peak = max(peak, nav)
                max_dd = min(max_dd, nav / peak - 1)
            period_rows.append([
                scenario["id"], split["id"], split["start"], split["end"], len(period_returns),
                total, annualized, annualized_vol, sharpe, max_dd if period_returns else None,
                benchmark_total, total - benchmark_total if total is not None and benchmark_total is not None else None,
            ])
        holdings_by_date: dict[str, list[dict[str, Any]]] = {}
        for holding in holdings:
            holdings_by_date.setdefault(holding["date"], []).append(holding)
        rebalance_dates = sorted({trade["date"] for trade in trades})
        scenario_correlations = []
        for day in rebalance_dates:
            codes = [row["code"] for row in holdings_by_date.get(day, [])]
            average_corr, pair_count = pairwise_correlation(
                codes, day, returns, dates_by_code,
                int(portfolio["evaluation"]["correlation_lookback_observations"]),
            )
            correlation_rows.append([scenario["id"], day, len(codes), pair_count, average_corr])
            if average_corr is not None:
                scenario_correlations.append(average_corr)
        average_corr = statistics.fmean(scenario_correlations) if scenario_correlations else None
        average_pairs = statistics.fmean([
            row[3] for row in correlation_rows if row[0] == scenario["id"]
        ]) if scenario_correlations else 0.0
        scenario_rows.append([
            scenario["id"], scenario["weighting"], scenario.get("risk_measure"),
            scenario.get("volatility_target_annualized"), 1 if risk_rules else 0, cost_profile,
            config["costs"]["commission_rate_per_side"], config["costs"]["slippage_rate_per_side"],
            strategy.get("max_turnover_per_rebalance"), strategy["holdings_count"],
            strategy["max_position_weight"], result["total_return"], result["annualized_return"],
            result["annualized_volatility"], result["sharpe"], result["max_drawdown"],
            result["benchmark_total_return"], result["excess_total_return"],
            result["total_turnover"], result["total_trades"], result["total_cost"],
            result["average_gross_exposure"], result["average_cash_weight"], result["average_hhi"],
            result["average_top1_weight"], result["average_top3_weight"],
            result["max_position_weight_observed"], average_corr, average_pairs,
        ])

    OUTPUT.mkdir(parents=True, exist_ok=True)
    compact(OUTPUT / "scenarios.json", "portfolio_scenarios", scenario_fields, scenario_rows)
    compact(OUTPUT / "correlations.json", "portfolio_correlations", correlation_fields, correlation_rows)
    compact(OUTPUT / "periods.json", "portfolio_periods", period_fields, period_rows)
    definitions = {
        "version": 1,
        "status": "exploratory_portfolio_overlay_not_strategy_validation",
        "common_start_date": common_start_date,
        "scenario_count": len(scenario_rows),
        "correlation_rebalance_observations": len(correlation_rows),
        "period_rows": len(period_rows),
        "period_splits": portfolio["splits"],
        "correlation_lookback_observations": portfolio["evaluation"]["correlation_lookback_observations"],
        "portfolio_config": portfolio,
        "limitations": [
            "The underlying momentum signal failed stage-6 robustness diagnostics and is used only as a controlled portfolio mechanics input.",
            "Inverse-volatility weights are not covariance-aware risk parity.",
            "Drawdown guards act only at monthly rebalance dates.",
            "The current ETF universe is not point-in-time and contains survivorship/membership bias.",
            "The equal-weight benchmark is descriptive and has no transaction costs.",
            "Correlation diagnostics use overlapping same-date ETF close-to-close observations and require at least 30 common observations.",
            "No market impact, order-book, limit-up/limit-down or broker-specific fee model is included.",
        ],
    }
    (OUTPUT / "definitions.json").write_text(json.dumps(definitions, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return {"scenarios": len(scenario_rows), "correlation_observations": len(correlation_rows), "period_rows": len(period_rows)}


if __name__ == "__main__":
    try:
        print(json.dumps({"status": "success", **run_portfolio_scenarios()}, ensure_ascii=False))
    except Exception as exc:
        print(f"Portfolio scenario run failed: {exc}", file=sys.stderr)
        raise SystemExit(1)
