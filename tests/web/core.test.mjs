import test from "node:test";
import assert from "node:assert/strict";
import { cls, date, esc, fmt, integer, money, number, p, pct, rows } from "../../web/core.js";

test("escapes all HTML-sensitive characters", () => {
  assert.equal(esc(`<&>"'`), "&lt;&amp;&gt;&quot;&#39;");
  assert.equal(esc(null), "");
});

test("normalizes finite numeric values and rejects missing or invalid values", () => {
  assert.equal(number("1.25"), 1.25);
  assert.equal(number(null), null);
  assert.equal(number("not-a-number"), null);
  assert.equal(number(Infinity), null);
});

test("formats percentages, numbers, integers and money without turning missing data into zero", () => {
  assert.equal(pct(0.12345), "12.35%");
  assert.equal(pct(null), "—");
  assert.equal(fmt(null), "—");
  assert.equal(integer(12.6), "13");
  assert.equal(money(12500), "1.3 万");
  assert.equal(money(null), "—");
});

test("formats dates and semantic return classes", () => {
  assert.equal(date("2026-12-27T00:00:00Z"), "2026-12-27");
  assert.equal(date(null), "—");
  assert.equal(cls(0.01), "positive");
  assert.equal(cls(-0.01), "negative");
  assert.equal(cls(0), "neutral");
  assert.equal(cls(null), "neutral");
  assert.equal(p(-0.1), '<span class="negative">-10.00%</span>');
});

test("converts column-oriented static JSON rows and tolerates an empty payload", () => {
  assert.deepEqual(rows({ fields: ["code", "price"], data: [["510300.SH", 4.2]] }), [
    { code: "510300.SH", price: 4.2 }
  ]);
  assert.deepEqual(rows({ fields: ["code"], data: [] }), []);
  assert.deepEqual(rows(null), []);
});
