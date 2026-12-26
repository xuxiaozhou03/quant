from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from run_pipeline import load_config, select_stages


class PipelineRunnerTests(unittest.TestCase):
    def test_pipeline_configuration_has_valid_ordered_dependencies(self):
        config = load_config(ROOT / "config" / "pipeline.json")
        order = config["stage_order"]
        self.assertEqual(order[0], "collection")
        self.assertEqual(order[-1], "web")
        for stage_id, stage in config["stages"].items():
            for dependency in stage.get("depends_on", []):
                self.assertLess(order.index(dependency), order.index(stage_id))

    def test_default_research_range_excludes_manual_collection(self):
        config = load_config(ROOT / "config" / "pipeline.json")
        defaults = config["default_range"]
        selected = select_stages(config, defaults["from_stage"], defaults["to_stage"])
        self.assertEqual(selected[0], "features")
        self.assertEqual(selected[-1], "web")
        self.assertNotIn("collection", selected)

    def test_full_range_includes_collection(self):
        config = load_config(ROOT / "config" / "pipeline.json")
        selected = select_stages(config, "collection", "web")
        self.assertEqual(selected, config["stage_order"])

    def test_invalid_or_reversed_range_is_rejected(self):
        config = load_config(ROOT / "config" / "pipeline.json")
        with self.assertRaises(ValueError):
            select_stages(config, "missing", "web")
        with self.assertRaises(ValueError):
            select_stages(config, "portfolio", "features")


if __name__ == "__main__":
    unittest.main()
