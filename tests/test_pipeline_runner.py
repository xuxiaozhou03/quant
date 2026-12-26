from __future__ import annotations

import sys
import tempfile
import unittest
from types import SimpleNamespace
from unittest.mock import patch
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from run_pipeline import execute, load_config, select_stages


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

    def test_execution_stops_on_first_failure_and_archives_failed_stage(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            config_path = root / "pipeline.json"
            config_path.write_text("{}", encoding="utf-8")
            config = {
                "tests": [],
                "stages": {
                    "first": {"description": "first", "required_outputs": [], "configs": [],
                              "commands": [["python", "fail.py"]], "timeout_minutes": 1},
                    "second": {"description": "second", "required_outputs": [], "configs": [],
                               "commands": [["python", "must_not_run.py"]], "timeout_minutes": 1},
                },
            }
            with patch("run_pipeline.ROOT", root), patch("run_pipeline.git_commit", return_value="abc123"), patch(
                "run_pipeline.subprocess.run", return_value=SimpleNamespace(returncode=1)
            ) as run_command:
                record = execute(config, ["first", "second"], skip_tests=True, config_path=config_path)
            self.assertEqual(record["status"], "failed")
            self.assertEqual(len(record["stages"]), 1)
            self.assertEqual(record["stages"][0]["stage"], "first")
            self.assertEqual(record["stages"][0]["status"], "failed")
            self.assertEqual(run_command.call_count, 1)
            self.assertTrue((root / record["log_path"]).is_file())


if __name__ == "__main__":
    unittest.main()
