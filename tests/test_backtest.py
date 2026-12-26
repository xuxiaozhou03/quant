import sys
import unittest
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from run_backtest import build_signal_schedule, compute_target_weights, covariance_matrix, estimate_portfolio_volatility, limit_trade_quantity, month_end_dates, risk_parity_weights, safe_price, select_gross_exposure


class BacktestTests(unittest.TestCase):
    def test_month_end_uses_last_global_trading_date(self):
        dates = ["2026-01-29", "2026-01-30", "2026-02-02", "2026-02-03"]
        self.assertEqual(month_end_dates(dates), ["2026-01-30", "2026-02-03"])

    def test_schedule_executes_on_next_global_market_date(self):
        etfs = [{"code": "A"}, {"code": "B"}, {"code": "C"}]
        features = {
            "A": {"2026-01-30": {"return_20d_rank": 1}, "2026-02-27": {"return_20d_rank": 2}},
            "B": {"2026-01-30": {"return_20d_rank": 2}, "2026-02-27": {"return_20d_rank": 1}},
            "C": {"2026-01-30": {"return_20d_rank": 3}, "2026-02-27": {"return_20d_rank": 3}},
        }
        dates = ["2026-01-30", "2026-02-02", "2026-02-27", "2026-03-02"]
        schedule, start = build_signal_schedule(etfs, features, dates, 2)
        self.assertEqual(start, "2026-01-30")
        self.assertEqual(schedule["2026-02-02"], ("2026-01-30", ["A", "B", "C"]))
        self.assertEqual(schedule["2026-03-02"], ("2026-02-27", ["B", "A", "C"]))

    def test_signal_schedule_ignores_future_feature_rows(self):
        etfs = [{"code": "A"}, {"code": "B"}]
        features = {
            "A": {
                "2026-01-30": {"return_20d_rank": 2},
                "2026-02-27": {"return_20d_rank": 1},
            },
            "B": {
                "2026-01-30": {"return_20d_rank": 1},
                "2026-02-27": {"return_20d_rank": 2},
            },
        }
        dates = ["2026-01-30", "2026-02-02", "2026-02-27", "2026-03-02"]
        schedule, _ = build_signal_schedule(etfs, features, dates, 2)
        self.assertEqual(schedule["2026-02-02"], ("2026-01-30", ["B", "A"]))
        self.assertEqual(schedule["2026-03-02"], ("2026-02-27", ["A", "B"]))

    def test_history_maturity_filter_uses_only_observations_up_to_signal_date(self):
        etfs = [{"code": "A"}, {"code": "B"}, {"code": "C"}]
        features = {
            "A": {"2026-01-29": {"return_20d_rank": 3}, "2026-01-30": {"return_20d_rank": 1}},
            "B": {"2026-01-30": {"return_20d_rank": 2}, "2026-02-27": {"return_20d_rank": 1}},
            "C": {"2026-01-29": {"return_20d_rank": 1}, "2026-01-30": {"return_20d_rank": 3}},
        }
        history = {
            code: sorted(rows) for code, rows in features.items()
        }
        dates = ["2026-01-29", "2026-01-30", "2026-02-02", "2026-02-27", "2026-03-02"]
        schedule, start = build_signal_schedule(
            etfs, features, dates, 2,
            feature_dates_by_code=history,
            minimum_history_observations=2,
        )
        self.assertEqual(start, "2026-01-30")
        self.assertEqual(schedule["2026-02-02"], ("2026-01-30", ["A", "C"]))

    def test_inverse_volatility_weights_are_capped_and_normalized(self):
        features = {
            "A": {"2026-01-30": {"volatility_20d": 0.10}},
            "B": {"2026-01-30": {"volatility_20d": 0.20}},
            "C": {"2026-01-30": {"volatility_20d": 0.40}},
            "D": {"2026-01-30": {"volatility_20d": 0.80}},
            "E": {"2026-01-30": {"volatility_20d": 0.50}},
        }
        weights = compute_target_weights(
            ["A", "B", "C", "D", "E"], features, "2026-01-30",
            weighting="inverse_volatility", risk_measure="volatility_20d",
            max_position_weight=0.4,
        )
        self.assertAlmostEqual(sum(weights.values()), 1.0)
        self.assertLessEqual(max(weights.values()), 0.4 + 1e-12)
        self.assertGreater(weights["A"], weights["B"])
        self.assertGreater(weights["B"], weights["C"])

    def test_inverse_volatility_skips_missing_risk_features(self):
        features = {
            "A": {"2026-01-30": {"volatility_20d": 0.10}},
            "B": {"2026-01-30": {"volatility_20d": None}},
        }
        weights = compute_target_weights(
            ["A", "B"], features, "2026-01-30",
            weighting="inverse_volatility", risk_measure="volatility_20d",
            max_position_weight=0.2,
        )
        self.assertEqual(weights, {"A": 0.2})

    def test_drawdown_guard_reduces_gross_exposure(self):
        controls = {
            "enabled": True,
            "max_gross_exposure": 1.0,
            "drawdown_rules": [
                {"drawdown_threshold": 0.2, "max_gross_exposure": 0.5},
                {"drawdown_threshold": 0.3, "max_gross_exposure": 0.25},
            ],
        }
        self.assertEqual(select_gross_exposure(0.75, 1.0, controls), 0.5)
        self.assertEqual(select_gross_exposure(0.65, 1.0, controls), 0.25)
        self.assertEqual(select_gross_exposure(0.95, 1.0, controls), 1.0)

    def test_risk_parity_equalizes_risk_for_diagonal_covariance(self):
        covariance = [
            [0.01, 0.0, 0.0],
            [0.0, 0.04, 0.0],
            [0.0, 0.0, 0.16],
        ]
        weights = risk_parity_weights(covariance)
        expected = [4 / 7, 2 / 7, 1 / 7]
        for actual, target in zip(weights, expected):
            self.assertAlmostEqual(actual, target, places=5)

    def test_volatility_estimator_uses_common_observations_up_to_signal_date(self):
        dates = [(date(2026, 1, 1) + timedelta(days=i)).isoformat() for i in range(40)]
        returns = {
            "A": {day: (i - 20) / 1000 for i, day in enumerate(dates)},
            "B": {day: (20 - i) / 1500 for i, day in enumerate(dates)},
        }
        weights = {"A": 0.5, "B": 0.5}
        estimated = estimate_portfolio_volatility(
            ["A", "B"], weights, returns, "2026-02-09", 60, 252,
        )
        self.assertIsNotNone(estimated)
        self.assertGreater(estimated, 0)

    def test_turnover_cap_respects_lot_size_and_remaining_budget(self):
        quantity, remaining = limit_trade_quantity(1000, 10.0, 100, 5500.0)
        self.assertEqual(quantity, 500)
        self.assertEqual(remaining, 500.0)
        uncapped, no_budget = limit_trade_quantity(1000, 10.0, 100, None)
        self.assertEqual(uncapped, 1000)
        self.assertIsNone(no_budget)

    def test_invalid_or_non_positive_execution_price_is_not_tradable(self):
        self.assertIsNone(safe_price(None, "open"))
        self.assertIsNone(safe_price({"open": None}, "open"))
        self.assertIsNone(safe_price({"open": 0}, "open"))
        self.assertIsNone(safe_price({"open": -1}, "open"))
        self.assertEqual(safe_price({"open": 1.25}, "open"), 1.25)


if __name__ == "__main__":
    unittest.main()
