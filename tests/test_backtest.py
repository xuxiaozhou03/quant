import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from run_backtest import build_signal_schedule, month_end_dates, safe_price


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

    def test_invalid_or_non_positive_execution_price_is_not_tradable(self):
        self.assertIsNone(safe_price(None, "open"))
        self.assertIsNone(safe_price({"open": None}, "open"))
        self.assertIsNone(safe_price({"open": 0}, "open"))
        self.assertIsNone(safe_price({"open": -1}, "open"))
        self.assertEqual(safe_price({"open": 1.25}, "open"), 1.25)


if __name__ == "__main__":
    unittest.main()
