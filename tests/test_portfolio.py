import sys
import unittest
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from run_portfolio_scenarios import pairwise_correlation, pearson


class PortfolioResearchTests(unittest.TestCase):
    def test_pearson_detects_perfect_positive_and_negative_correlation(self):
        values = list(range(40))
        self.assertAlmostEqual(pearson(values, values), 1.0)
        self.assertAlmostEqual(pearson(values, list(reversed(values))), -1.0)

    def test_pairwise_correlation_uses_only_observations_up_to_date(self):
        dates = [(date(2026, 1, 1) + timedelta(days=i)).isoformat() for i in range(40)]
        left = {day: float(i) for i, day in enumerate(dates)}
        right = {day: float(i * 2) for i, day in enumerate(dates)}
        left["2026-02-10"] = 10000.0
        right["2026-02-10"] = -10000.0
        future_date = "2026-02-10"
        dates_by_code = {"A": dates + [future_date], "B": dates + [future_date]}
        average, count = pairwise_correlation(
            ["A", "B"], "2026-02-09",
            {"A": left, "B": right}, dates_by_code, 60,
        )
        self.assertEqual(count, 1)
        self.assertAlmostEqual(average, 1.0)

    def test_pairwise_correlation_requires_minimum_common_history(self):
        dates = [(date(2026, 1, 1) + timedelta(days=i)).isoformat() for i in range(20)]
        series = {day: float(i) for i, day in enumerate(dates)}
        average, count = pairwise_correlation(
            ["A", "B"], dates[-1],
            {"A": series, "B": series}, {"A": dates, "B": dates}, 60,
        )
        self.assertIsNone(average)
        self.assertEqual(count, 0)


if __name__ == "__main__":
    unittest.main()
