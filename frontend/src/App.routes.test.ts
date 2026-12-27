import { describe, expect, it } from "vitest";
import { parseHashRoute } from "./App";

describe("hash route parsing", () => {
  it("keeps the market and ETF list routes", () => {
    expect(parseHashRoute("#/")).toEqual({ page: "market" });
    expect(parseHashRoute("#/etfs")).toEqual({ page: "etfs" });
    expect(parseHashRoute("#/etf")).toEqual({ page: "etfs" });
  });

  it("decodes ETF detail codes and rejects malformed encodings safely", () => {
    expect(parseHashRoute("#/etfs/510300.SH")).toEqual({ page: "etf-detail", code: "510300.SH" });
    expect(parseHashRoute("#/etfs/510300%2ESH")).toEqual({ page: "etf-detail", code: "510300.SH" });
    expect(parseHashRoute("#/etfs/%E0%A4%A")).toEqual({ page: "etfs" });
  });
});
