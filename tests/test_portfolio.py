import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from run_portfolio_scenarios import pairwise_correlation, pearson


class PortfolioResearchTests(unittest.TestCase):
    def test_pearson_detects_perfect_positive_and_negative_correlation(self):
        values = list(range(40))
        self.assertAlmostEqual(pearson(values, values), 1.0)
        self.assertAlmostEqual(pearson(values, list(reversed(values))), -1.0)

    def test_pairwise_correlation_uses_only_observations_up_to_date(self):
        dates = [f"2026-01-{i:02d}" for i in range(1, 41)]
        left = {day: float(i) for i, day in enumerate(dates)}
        right = {day: float(i * 2) for i, day in enumerate(dates)}
        left["2026-02-10"] = 10000.0
        right["2026-02-10"] = -10000.0
        dates_by_code = {"A": dates, "B": dates}
        average, count = pairwise_correlation(
            ["A", "B"], "2026-02-09",
            {"A": left, "B": right}, dates_by_code, 60,
        )
        self.assertEqual(count, 1)
        self.assertAlmostEqual(average, 1.0)

    def test_pairwise_correlation_requires_minimum_common_history(self):
        dates = [f"2026-01-{i:02d}" for i in range(1, 21)]
        series = {day: float(i) for i, day in enumerate(dates)}
        average, count = pairwise_correlation(
            ["A", "B"], dates[-1],
            {"A": series, "B": series}, {"A": dates, "B": dates}, 60,
        )
        self.assertIsNone(average)
        self.assertEqual(count, 0)


if __name__ == "__main__":
    unittest.main()
