import sys
import unittest
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from build_market_analysis import (
    breadth, market_daily_rows, quantile, latest_etf_panel,
)


class MarketAnalysisTests(unittest.TestCase):
    def test_quantile_linear_interpolation(self):
        self.assertEqual(quantile([1.0], 0.5), 1.0)
        self.assertEqual(quantile([1.0, 2.0, 3.0], 0.5), 2.0)
        self.assertAlmostEqual(quantile([0.0, 10.0], 0.25), 2.5)
        self.assertIsNone(quantile([], 0.5))

    def test_breadth_excludes_missing_and_uses_zero_as_unchanged(self):
        result = breadth([0.1, -0.1, 0.0])
        self.assertEqual(result["count"], 3)
        self.assertEqual(result["advancers"], 1)
        self.assertEqual(result["decliners"], 1)
        self.assertEqual(result["unchanged"], 1)
        self.assertAlmostEqual(result["advancing_ratio"], 1 / 3)
        empty = breadth([])
        self.assertEqual(empty["count"], 0)
        self.assertIsNone(empty["advancing_ratio"])

    def test_daily_market_stats_and_explainable_state(self):
        features = {}
        start = date(2026, 1, 1)
        for code_num in range(30):
            code = f"ETF{code_num:03d}"
            rows = []
            for offset in range(60):
                day = (start + timedelta(days=offset)).isoformat()
                rows.append({
                    "date": day,
                    "return_1d": 0.01 if code_num % 3 else 0.0,
                    "return_5d": 0.02,
                    "return_20d": 0.02 + code_num / 1000,
                    "return_60d": 0.05,
                    "volatility_20d": 0.05 + code_num / 1000,
                    "volatility_60d": 0.12,
                    "max_drawdown_20d": -0.02,
                    "max_drawdown_60d": -0.04,
                    "amount_ma_20d": 1000.0 + code_num,
                    "amount_ma_60d": 900.0 + code_num,
                })
            features[code] = rows

        fields, output = market_daily_rows(features)
        self.assertEqual(len(output), 60)
        last = dict(zip(fields, output[-1]))
        self.assertEqual(last["etf_count"], 30)
        self.assertEqual(last["return_20d_count"], 30)
        self.assertEqual(
            last["return_20d_advancers"] + last["return_20d_decliners"] + last["return_20d_unchanged"],
            last["return_20d_count"],
        )
        self.assertEqual(last["trend_state"], "strong")
        self.assertEqual(last["risk_state"], "high")
        self.assertEqual(last["market_state"], "strong_high_risk")
        self.assertEqual(last["volatility_20d_median_percentile"], 100.0)
        self.assertEqual(last["amount_ma_20d_total"], sum(1000.0 + n for n in range(30)))
        self.assertEqual(last["return_20d_volatility_20d_pair_count"], 30)
        self.assertAlmostEqual(last["return_20d_volatility_20d_correlation"], 1.0)

    def test_trend_requires_minimum_sample(self):
        features = {
            "A": [{"date": "2026-01-01", "return_20d": 0.1, "volatility_20d": 0.1}],
            "B": [{"date": "2026-01-01", "return_20d": 0.1, "volatility_20d": 0.1}],
        }
        fields, output = market_daily_rows(features)
        row = dict(zip(fields, output[0]))
        self.assertEqual(row["trend_state"], "insufficient")
        self.assertEqual(row["market_state"], "insufficient")

    def test_latest_panel_uses_one_global_latest_date_and_no_aggregate_score(self):
        etfs = [
            {"code": "A", "name": "ETF A", "index_name": "Index A", "index_code": "I-A", "scale": 100},
            {"code": "B", "name": "ETF B", "index_name": "Index B", "index_code": "I-B", "scale": 200},
        ]
        features = {
            "A": [
                {"date": f"2026-01-{i + 1:02d}", "return_20d": 0.10 + i * 0.01, "return_20d_rank": rank}
                for i, rank in enumerate([100, 50, 45, 44, 43, 42, 40])
            ],
            "B": [
                {"date": f"2026-01-{i + 1:02d}", "return_20d": -0.10, "return_20d_rank": 2}
                for i in range(7)
            ],
        }
        day, fields, rows = latest_etf_panel(etfs, features)
        self.assertEqual(day, "2026-01-07")
        self.assertEqual(len(rows), 2)
        panel_row = dict(zip(fields, rows[0]))
        self.assertEqual(panel_row["code"], "A")
        self.assertEqual(panel_row["return_20d_rank_change_5d"], 10)
        self.assertAlmostEqual(panel_row["return_20d_momentum_change_5d"], 0.05)
        self.assertEqual(panel_row["return_20d_top_quintile_days_20d"], 7)
        self.assertNotIn("strength_score", fields)


if __name__ == "__main__":
    unittest.main()
