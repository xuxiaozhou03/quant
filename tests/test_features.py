import json
import math
import statistics
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from build_features import calculate_etf, competition_ranks, rolling_max_drawdown, safe_ratio, update_zscore


class FeatureBuilderTests(unittest.TestCase):
    def test_competition_ranks_and_missing_values(self):
        records = {
            "A": [{"date": "2026-01-02", "return_1d": 0.1}],
            "B": [{"date": "2026-01-02", "return_1d": 0.1}],
            "C": [{"date": "2026-01-02", "return_1d": -0.1}],
            "D": [{"date": "2026-01-02", "return_1d": None}],
        }
        competition_ranks(records)
        self.assertEqual(records["A"][0]["return_1d_rank"], 1)
        self.assertEqual(records["B"][0]["return_1d_rank"], 1)
        self.assertEqual(records["C"][0]["return_1d_rank"], 3)
        self.assertIsNone(records["D"][0]["return_1d_rank"])

    def test_ranks_use_persisted_eight_decimal_precision(self):
        records = {
            "A": [{"date": "2026-01-02", "return_1d": 0.100000001}],
            "B": [{"date": "2026-01-02", "return_1d": 0.100000002}],
            "C": [{"date": "2026-01-02", "return_1d": 0.09}],
        }
        competition_ranks(records)
        self.assertEqual(records["A"][0]["return_1d_rank"], 1)
        self.assertEqual(records["B"][0]["return_1d_rank"], 1)
        self.assertEqual(records["C"][0]["return_1d_rank"], 3)

    def test_rank_directions_for_risk_liquidity_and_valuation(self):
        records = {
            "A": [{
                "date": "2026-01-02", "return_1d": 0.2,
                "volatility_20d": 0.1, "max_drawdown_20d": -0.05,
                "amount_ma_20d": 200.0, "pe_percentile": 20.0,
            }],
            "B": [{
                "date": "2026-01-02", "return_1d": 0.1,
                "volatility_20d": 0.2, "max_drawdown_20d": -0.1,
                "amount_ma_20d": 100.0, "pe_percentile": 30.0,
            }],
        }
        competition_ranks(records)
        a, b = records["A"][0], records["B"][0]
        self.assertEqual(a["return_1d_rank"], 1)
        self.assertEqual(a["volatility_20d_rank"], 1)
        self.assertEqual(a["max_drawdown_20d_rank"], 1)
        self.assertEqual(a["amount_ma_20d_rank"], 1)
        self.assertEqual(a["pe_percentile_rank"], 1)
        self.assertEqual(b["return_1d_rank"], 2)
        self.assertEqual(b["volatility_20d_rank"], 2)
        self.assertEqual(b["max_drawdown_20d_rank"], 2)
        self.assertEqual(b["amount_ma_20d_rank"], 2)
        self.assertEqual(b["pe_percentile_rank"], 2)

    def test_calculate_etf_window_features_against_known_values(self):
        closes = [100.0 + i for i in range(20)] + [110.0]
        fields = ["date", "open", "high", "low", "close", "volume", "amount", "change", "change_pct"]
        rows = []
        for i, close in enumerate(closes):
            rows.append([
                f"2026-01-{i + 1:02d}", close, close + 1, close - 1, close,
                float(i + 1), float(i + 1) * 10, 0.0, 0.0,
            ])
        kline = {"code": "TEST", "adjustment": "前复权", "fields": fields, "data": rows}

        with tempfile.TemporaryDirectory() as temp_dir:
            with patch("build_features.DATA", Path(temp_dir)):
                result = calculate_etf("TEST", "INDEX", kline)

        last = result[-1]
        expected_returns = [closes[i] / closes[i - 1] - 1 for i in range(1, len(closes))]
        expected_volatility = statistics.stdev(expected_returns) * math.sqrt(252)
        expected_amount_ma = statistics.fmean([float(i) * 10 for i in range(2, 22)])
        self.assertAlmostEqual(last["return_1d"], closes[-1] / closes[-2] - 1)
        self.assertAlmostEqual(last["return_5d"], closes[-1] / closes[-6] - 1)
        self.assertAlmostEqual(last["return_20d"], closes[-1] / closes[0] - 1)
        self.assertAlmostEqual(last["price_position_20d"], (closes[-1] - 100) / (120 - 100))
        self.assertAlmostEqual(last["volatility_20d"], expected_volatility)
        self.assertAlmostEqual(last["max_drawdown_20d"], 110 / 119 - 1)
        self.assertAlmostEqual(last["amount_ma_20d"], expected_amount_ma)
        self.assertIsNone(result[0]["return_1d"])
        self.assertIsNone(result[19]["volatility_20d"])

    def test_drawdown(self):
        self.assertAlmostEqual(rolling_max_drawdown([100, 110, 99, 105]), -0.1)

    def test_safe_ratio(self):
        self.assertIsNone(safe_ratio(1, 0))
        self.assertEqual(safe_ratio(4, 2), 2)

    def test_expanding_zscore_uses_only_valid_observations(self):
        state = [0.0, 0.0, 0.0]
        self.assertIsNone(update_zscore(None, state))
        result = None
        for value in range(1, 61):
            result = update_zscore(float(value), state)
        self.assertIsNotNone(result)
        self.assertEqual(state[0], 60)


if __name__ == "__main__":
    unittest.main()
