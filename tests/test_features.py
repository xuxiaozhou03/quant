import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from build_features import competition_ranks, rolling_max_drawdown, safe_ratio, update_zscore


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
