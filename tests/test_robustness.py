import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from run_robustness import metrics


class RobustnessTests(unittest.TestCase):
    def test_period_metrics_compound_daily_returns(self):
        result = metrics([0.10, -0.05], [0.02, 0.01], 252)
        self.assertAlmostEqual(result["total_return"], 1.10 * 0.95 - 1)
        self.assertAlmostEqual(result["benchmark_total_return"], 1.02 * 1.01 - 1)
        self.assertEqual(result["valid_days"], 2)
        self.assertLessEqual(result["max_drawdown"], 0)

    def test_empty_period_has_null_metrics(self):
        result = metrics([], [], 252)
        self.assertEqual(result["valid_days"], 0)
        self.assertIsNone(result["total_return"])
        self.assertIsNone(result["sharpe"])


if __name__ == "__main__":
    unittest.main()
