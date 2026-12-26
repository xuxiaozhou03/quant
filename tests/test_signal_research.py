import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from build_signal_research import average_ranks, evaluate_cross_section, forward_returns, spearman


class SignalResearchTests(unittest.TestCase):
    def test_forward_return_uses_next_open_and_horizon_close(self):
        klines = [
            {"date": f"2026-01-0{i+1}", "open": 10.0 + i, "close": 10.5 + i}
            for i in range(6)
        ]
        labels = forward_returns(klines, {row["date"]: i for i, row in enumerate(klines)}, "2026-01-01")
        self.assertAlmostEqual(labels[1], 11.5 / 11.0 - 1)
        self.assertAlmostEqual(labels[5], 15.5 / 11.0 - 1)
        self.assertIsNone(labels[60])

    def test_average_ranks_handles_ties(self):
        self.assertEqual(average_ranks([10.0, 10.0, 20.0]), [1.5, 1.5, 3.0])

    def test_spearman_direction(self):
        self.assertAlmostEqual(spearman(list(range(30)), list(range(30))), 1.0)
        self.assertAlmostEqual(spearman(list(range(30)), list(reversed(range(30)))), -1.0)

    def test_cross_section_uses_same_valid_label_denominator(self):
        items = []
        for i in range(30):
            items.append({
                "code": f"E{i:02d}",
                "signals": {"score": float(i)},
                "labels": {5: float(i) / 100},
            })
        items.append({"code": "MISSING", "signals": {"score": 100.0}, "labels": {5: None}})
        result = evaluate_cross_section(items, "score", 5)
        self.assertEqual(result["count"], 30)
        self.assertEqual(result["top_count"], 6)
        self.assertEqual(result["bottom_count"], 6)
        self.assertGreater(result["spread"], 0)
        self.assertGreater(result["rank_ic"], 0)


if __name__ == "__main__":
    unittest.main()
