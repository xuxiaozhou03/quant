import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from data_validation import validate_etf_list, validate_kline, validate_valuation

ETF_FIELDS = ["code", "name", "scale", "index_name", "index_code", "premium_rate_pct"]
KLINE_FIELDS = ["date", "open", "high", "low", "close", "volume", "amount", "change", "change_pct"]
VAL_FIELDS = ["date", "value", "historical_percentile"]


class ValidationTests(unittest.TestCase):
    def test_valid_etf_list(self):
        validate_etf_list({"fields": ETF_FIELDS, "data": [
            ["510300.SH", "沪深300ETF", 100_000_000, "沪深300", "000300.SH", 0.1],
            ["510500.SH", "中证500ETF", 90_000_000, "中证500", "000905.SH", None],
        ]})

    def test_reject_duplicate_index(self):
        with self.assertRaises(ValueError):
            validate_etf_list({"fields": ETF_FIELDS, "data": [
                ["510300.SH", "ETF A", 100_000_000, "指数A", "000300.SH", 0],
                ["510500.SH", "ETF B", 90_000_000, "指数A", "000300.SH", 0],
            ]})

    def test_reject_invalid_ohlc(self):
        with self.assertRaises(ValueError):
            validate_kline({"code": "510300.SH", "adjustment": "前复权",
                "fields": KLINE_FIELDS, "data": [
                    ["2026-01-02", 10, 9, 8, 8.5, 100, 1000, 0, 0]
                ]}, "510300.SH")

    def test_reject_duplicate_kline_date(self):
        row = ["2026-01-02", 10, 11, 9, 10, 100, 1000, 0, 0]
        with self.assertRaises(ValueError):
            validate_kline({"code": "510300.SH", "adjustment": "前复权",
                "fields": KLINE_FIELDS, "data": [row, row]}, "510300.SH")

    def test_reject_percentile_out_of_range(self):
        with self.assertRaises(ValueError):
            validate_valuation({"index_code": "000300.SH", "valuation_type": "PE",
                "fields": VAL_FIELDS, "data": [["2026-01-02", 12.5, 101]]},
                "000300.SH", "PE")

    def test_valid_valuation(self):
        validate_valuation({"index_code": "000300.SH", "valuation_type": "PE",
            "fields": VAL_FIELDS, "data": [
                ["2026-01-02", 12.5, 45.0],
                ["2026-01-03", 12.6, 46.0],
            ]}, "000300.SH", "PE")


if __name__ == "__main__":
    unittest.main()
