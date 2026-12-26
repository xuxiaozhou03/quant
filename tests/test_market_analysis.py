import json
import sys
import tempfile
import unittest
from datetime import date, timedelta
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from build_market_analysis import (
    breadth, market_daily_rows, quantile, latest_etf_panel, index_valuation_panel,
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

    def test_risk_percentile_uses_market_date_window_not_last_valid_count(self):
        rows = []
        start = date(2026, 1, 1)
        for offset in range(261):
            day = (start + timedelta(days=offset)).isoformat()
            volatility = 0.1 if offset < 60 else (0.2 if offset == 260 else None)
            rows.append({
                "date": day,
                "return_20d": None,
                "volatility_20d": volatility,
            })
        fields, output = market_daily_rows({"A": rows})
        last = dict(zip(fields, output[-1]))
        self.assertEqual(last["risk_sample_count"], 1)
        self.assertEqual(last["risk_history_valid_count"], 52)
        self.assertEqual(last["risk_state"], "insufficient")
        self.assertIsNone(last["volatility_20d_median_percentile"])

    def test_trend_requires_minimum_sample(self):
        features = {
            "A": [{"date": "2026-01-01", "return_20d": 0.1, "volatility_20d": 0.1}],
            "B": [{"date": "2026-01-01", "return_20d": 0.1, "volatility_20d": 0.1}],
        }
        fields, output = market_daily_rows(features)
        row = dict(zip(fields, output[0]))
        self.assertEqual(row["trend_state"], "insufficient")
        self.assertEqual(row["market_state"], "insufficient")

    def test_index_valuation_is_exact_date_aligned_and_descriptive(self):
        etf = {"code": "A", "index_code": "IDX", "index_name": "Index"}
        index_fields = ["date", "pe_value", "pe_percentile", "pe_change_20d", "pe_zscore",
                        "pb_value", "pb_percentile", "pb_change_20d", "pb_zscore",
                        "ps_value", "ps_percentile", "ps_change_20d", "ps_zscore"]
        index_data = []
        etf_rows = []
        start = date(2026, 1, 1)
        for i in range(30):
            day = (start + timedelta(days=i)).isoformat()
            index_data.append([day, 10 + i, float(i), float(i) / 1000, 0.1,
                               1 + i / 100, float(i), float(i) / 1000, 0.1,
                               2 + i / 100, float(i), float(i) / 1000, 0.1])
            etf_rows.append({"date": day, "return_20d": float(i) / 100})
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            (root / "index").mkdir()
            (root / "index" / "IDX.json").write_text(json.dumps({"fields": index_fields, "data": index_data}), encoding="utf-8")
            with patch("build_market_analysis.FEATURES", root):
                fields, rows = index_valuation_panel([etf], {"A": etf_rows})
        result = dict(zip(fields, rows[0]))
        self.assertEqual(result["valuation_level"], "tracking_index")
        self.assertEqual(result["feature_date"], (start + timedelta(days=29)).isoformat())
        self.assertEqual(result["pe_percentile_return_20d_pair_count"], 30)
        self.assertEqual(result["pe_change_20d_return_20d_pair_count"], 30)
        self.assertAlmostEqual(result["pe_percentile_return_20d_correlation"], 1.0)
        self.assertAlmostEqual(result["pe_change_20d_return_20d_correlation"], 1.0)
        self.assertAlmostEqual(result["pb_percentile_return_20d_correlation"], 1.0)
        self.assertAlmostEqual(result["ps_percentile_return_20d_correlation"], 1.0)

    def test_latest_panel_uses_one_global_latest_date_and_no_aggregate_score(self):
        etfs = [
            {"code": "A", "name": "ETF A", "index_name": "Index A", "index_code": "I-A", "scale": 100},
            {"code": "B", "name": "ETF B", "index_name": "Index B", "index_code": "I-B", "scale": 200},
        ]
        features = {
            "A": [
                {"date": f"2026-01-{i + 1:02d}", "return_20d": 0.10 + i * 0.01, "return_20d_rank": rank}
                for i, rank in enumerate([2, 2, 2, 2, 2, 2, 1])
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
        self.assertEqual(panel_row["return_20d_rank_change_5d"], 1)
        self.assertAlmostEqual(panel_row["return_20d_momentum_change_5d"], 0.05)
        self.assertEqual(panel_row["return_20d_top_quintile_days_20d"], 1)
        self.assertNotIn("strength_score", fields)


if __name__ == "__main__":
    unittest.main()
