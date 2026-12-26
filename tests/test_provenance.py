from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from write_provenance import describe_path, sha256_file, write_record


class ProvenanceTests(unittest.TestCase):
    def test_file_descriptor_contains_content_hash(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "input.json"
            path.write_text('{"value":1}', encoding="utf-8")
            descriptor = describe_path(str(path))
            self.assertEqual(descriptor["kind"], "file")
            self.assertEqual(descriptor["sha256"], sha256_file(path))
            self.assertEqual(descriptor["size_bytes"], path.stat().st_size)

    def test_directory_descriptor_is_stable_for_same_file_listing(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "a.json").write_text("{}", encoding="utf-8")
            (root / "nested").mkdir()
            (root / "nested" / "b.json").write_text("[]", encoding="utf-8")
            first = describe_path(str(root))
            second = describe_path(str(root))
            self.assertEqual(first["file_count"], 2)
            self.assertEqual(first["size_bytes"], 4)
            self.assertEqual(first["file_listing_sha256"], second["file_listing_sha256"])

    def test_record_links_code_config_inputs_and_outputs(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            input_path = root / "input.json"
            input_path.write_text('{"input":true}', encoding="utf-8")
            output_path = root / "provenance.json"
            record = write_record(
                "unit_test",
                output_path,
                ["config/backtest.json"],
                [str(input_path)],
                [str(input_path)],
            )
            saved = json.loads(output_path.read_text(encoding="utf-8"))
            self.assertEqual(saved["stage"], "unit_test")
            self.assertEqual(saved["source_commit"], record["source_commit"])
            self.assertEqual(saved["configs"][0]["path"], "config/backtest.json")
            self.assertEqual(saved["configs"][0]["sha256"], sha256_file(ROOT / "config/backtest.json"))
            self.assertEqual(saved["inputs"][0]["sha256"], sha256_file(input_path))
            self.assertEqual(saved["outputs"][0]["sha256"], sha256_file(input_path))


if __name__ == "__main__":
    unittest.main()
