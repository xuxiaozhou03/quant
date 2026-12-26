from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from collection_transaction import run_transaction


ETF_FIELDS = ["code", "name", "scale", "index_name", "index_code", "premium_rate_pct"]
KLINE_FIELDS = ["date", "open", "high", "low", "close", "volume", "amount", "change", "change_pct"]


def etf_payload(name: str) -> dict:
    return {"fields": ETF_FIELDS, "data": [["510300.SH", name, 40_000_000, "沪深300", "000300.SH", None]]}


def kline_payload(close: float) -> dict:
    return {
        "code": "510300.SH",
        "adjustment": "前复权",
        "fields": KLINE_FIELDS,
        "data": [["2026-12-25", close, close, close, close, 1000, 10000, 0, 0]],
    }


class FakeCollector:
    def __init__(self, result: int, report_status: str, task_status: dict):
        self.result = result
        self.report_status = report_status
        self.task_status = task_status
        self.DATA = None
        self.OUT = None
        self.STATUS_PATH = None
        self.save_json = None

    def run(self) -> int:
        self.save_json(self.DATA / "etf" / "list.json", etf_payload("staged"))
        self.save_json(self.DATA / "klines" / "510300.SH.json", kline_payload(2.0))
        self.save_json(self.DATA / "status.json", {
            "version": 1,
            "active_run": {"mode": "incremental", "completed": True},
            "tasks": self.task_status,
        })
        self.OUT.mkdir(parents=True, exist_ok=True)
        (self.OUT / "validation-report.json").write_text(
            json.dumps({"overall_status": self.report_status}), encoding="utf-8"
        )
        return self.result


class CollectionTransactionTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.data = self.root / "data"
        self.output = self.root / "output"
        (self.data / "etf").mkdir(parents=True)
        (self.data / "klines").mkdir(parents=True)
        (self.data / "etf" / "list.json").write_text(json.dumps(etf_payload("original")), encoding="utf-8")
        (self.data / "klines" / "510300.SH.json").write_text(json.dumps(kline_payload(1.0)), encoding="utf-8")
        (self.data / "status.json").write_text(json.dumps({
            "version": 1,
            "active_run": {"mode": "incremental", "completed": True},
            "tasks": {
                "etfs": {"status": "success", "attempts": 0},
                "510300.SH_kline": {"status": "success", "attempts": 0},
            },
        }), encoding="utf-8")

    def tearDown(self):
        self.temp.cleanup()

    def read(self, path: Path):
        return json.loads(path.read_text(encoding="utf-8"))

    def test_success_promotes_all_staged_datasets(self):
        collector = FakeCollector(0, "passed", {
            "etfs": {"status": "success"},
            "510300.SH_kline": {"status": "success"},
        })
        result = run_transaction(collector, data_dir=self.data, output_dir=self.output)
        self.assertEqual(result, 0)
        self.assertEqual(self.read(self.data / "etf" / "list.json")["data"][0][1], "staged")
        self.assertEqual(self.read(self.data / "klines" / "510300.SH.json")["data"][0][4], 2.0)
        self.assertFalse((self.output / ".collection-backup-data").exists())

    def test_failure_rolls_back_data_and_persists_only_failure_status(self):
        collector = FakeCollector(1, "partial", {
            "etfs": {"status": "success"},
            "510300.SH_kline": {"status": "success"},
            "000300.SH_valuation": {"status": "failed", "attempts": 1, "last_error": "simulated"},
        })
        result = run_transaction(collector, data_dir=self.data, output_dir=self.output)
        self.assertEqual(result, 1)
        self.assertEqual(self.read(self.data / "etf" / "list.json")["data"][0][1], "original")
        self.assertEqual(self.read(self.data / "klines" / "510300.SH.json")["data"][0][4], 1.0)
        status = self.read(self.data / "status.json")
        self.assertEqual(status["tasks"]["etfs"]["status"], "success")
        self.assertEqual(status["tasks"]["510300.SH_kline"]["status"], "success")
        self.assertEqual(status["tasks"]["000300.SH_valuation"]["status"], "failed")
        self.assertFalse((self.output / ".collection-transaction").exists())

    def test_failed_force_run_does_not_mark_discarded_successes_as_complete(self):
        import os
        old_force = os.environ.get("FORCE")
        os.environ["FORCE"] = "true"
        try:
            collector = FakeCollector(1, "partial", {
                "etfs": {"status": "success"},
                "510300.SH_kline": {"status": "success"},
            })
            result = run_transaction(collector, data_dir=self.data, output_dir=self.output)
        finally:
            if old_force is None:
                os.environ.pop("FORCE", None)
            else:
                os.environ["FORCE"] = old_force
        self.assertEqual(result, 1)
        status = self.read(self.data / "status.json")
        self.assertEqual(status["tasks"]["etfs"]["status"], "pending")
        self.assertEqual(status["tasks"]["510300.SH_kline"]["status"], "pending")
        self.assertEqual(self.read(self.data / "etf" / "list.json")["data"][0][1], "original")


if __name__ == "__main__":
    unittest.main()
