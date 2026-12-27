import { describe, expect, it } from "vitest";
import { formatMoney, formatNumber, formatPercent, toFiniteNumber } from "./format";

describe("toFiniteNumber", () => {
  it.each([
    [null, null],
    [undefined, null],
    ["", null],
    ["   ", null],
    ["not-a-number", null],
    [Number.NaN, null],
    [Number.POSITIVE_INFINITY, null],
    ["12.5", 12.5],
    [0, 0],
  ])("normalizes %s to %s", (input, expected) => {
    expect(toFiniteNumber(input)).toBe(expected);
  });
});

describe("formatPercent", () => {
  it("formats decimal returns as percentages", () => {
    expect(formatPercent(0.12345)).toBe("12.35%");
    expect(formatPercent(-0.01234)).toBe("-1.23%");
  });

  it("preserves zero and missing values", () => {
    expect(formatPercent(0)).toBe("0.00%");
    expect(formatPercent(null)).toBe("—");
  });

  it("supports an explicit precision", () => {
    expect(formatPercent(0.123456, 3)).toBe("12.346%");
  });
});

describe("formatNumber", () => {
  it("uses zh-CN grouping and requested precision", () => {
    expect(formatNumber(12345.678, 2)).toBe("12,345.68");
  });

  it("does not convert missing values to zero", () => {
    expect(formatNumber(undefined)).toBe("—");
  });
});

describe("formatMoney", () => {
  it.each([
    [999, "999"],
    [10000, "1.0 万"],
    [125000, "12.5 万"],
    [100000000, "1.00 亿"],
    [1234567890, "12.35 亿"],
  ])("formats %s as %s", (input, expected) => {
    expect(formatMoney(input)).toBe(expected);
  });
});
