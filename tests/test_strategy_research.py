import copy
import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from validate_research_hypotheses import validate_catalog


class ResearchHypothesisTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        path = Path(__file__).resolve().parents[1] / "research" / "hypotheses.json"
        cls.catalog = json.loads(path.read_text(encoding="utf-8"))

    def test_catalogue_is_valid_and_unvalidated(self):
        validate_catalog(self.catalog)
        self.assertEqual(len(self.catalog["hypotheses"]), 7)
        self.assertEqual(self.catalog["status"], "research_candidates_not_validated")

    def test_duplicate_hypothesis_id_is_rejected(self):
        changed = copy.deepcopy(self.catalog)
        changed["hypotheses"][1]["id"] = changed["hypotheses"][0]["id"]
        with self.assertRaises(ValueError):
            validate_catalog(changed)

    def test_valuation_signal_without_lag_is_rejected(self):
        changed = copy.deepcopy(self.catalog)
        changed["hypotheses"][-1]["lag_observations"] = 0
        with self.assertRaises(ValueError):
            validate_catalog(changed)

    def test_unknown_baseline_is_rejected(self):
        changed = copy.deepcopy(self.catalog)
        changed["hypotheses"][0]["baseline_ids"] = ["UNKNOWN"]
        with self.assertRaises(ValueError):
            validate_catalog(changed)

    def test_catalogue_cannot_claim_validated(self):
        changed = copy.deepcopy(self.catalog)
        changed["status"] = "validated"
        with self.assertRaises(ValueError):
            validate_catalog(changed)


if __name__ == "__main__":
    unittest.main()
