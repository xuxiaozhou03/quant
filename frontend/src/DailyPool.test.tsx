import { afterEach, describe, expect, it, vi } from "vitest";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import DailyPool from "./DailyPool";
import { staticDataClient } from "./lib/data-client";

const manifest = {
  latest_feature_date: "2026-12-25",
  universe: { etf_count: 2 },
  etfs: [
    { code: "510300.SH", name: "沪深300ETF", category_name: "沪深300", kline_path: "etf/510300.json" },
    { code: "159915.SZ", name: "创业板ETF", category_name: "创业板", kline_path: "etf/159915.json" },
  ],
};
const candles = {
  fields: ["date", "open", "high", "low", "close", "volume"],
  data: Array.from({ length: 25 }, (_, index) => {
    const close = 4 + index * 0.02;
    return [`2026-11-${String(index + 1).padStart(2, "0")}`, close - 0.01, close + 0.03, close - 0.04, close, 1000 + index * 10];
  }),
};

afterEach(() => {
  staticDataClient.clear();
  localStorage.clear();
  vi.unstubAllGlobals();
  window.location.hash = "";
});

describe("daily ETF pool", () => {
  it("shows all three candle periods and persists a selected ETF for today", async () => {
    vi.stubGlobal("fetch", vi.fn(async (input: RequestInfo | URL) => {
      const url = String(input);
      const payload = url.endsWith("/manifest.json") ? manifest : candles;
      return new Response(JSON.stringify(payload), { status: 200, headers: { "Content-Type": "application/json" } });
    }));
    render(<DailyPool />);
    await screen.findByText("当天入选 ETF 池");
    fireEvent.click(screen.getByRole("button", { name: /继续选/ }));
    expect(await screen.findByText("沪深300ETF")).toBeInTheDocument();
    expect(await screen.findByRole("img", { name: "日 K K线与布林带" })).toBeInTheDocument();
    expect(screen.getByRole("img", { name: "周 K K线与布林带" })).toBeInTheDocument();
    expect(screen.getByRole("img", { name: "月 K K线与布林带" })).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: /加入当天池/ }));
    await waitFor(() => expect(screen.getByText("创业板ETF")).toBeInTheDocument());
    fireEvent.click(screen.getByRole("button", { name: /返回首页/ }));
    await screen.findByText("当天入选 ETF 池");
    expect(screen.getByText("沪深300ETF")).toBeInTheDocument();
    expect(Object.keys(localStorage).some((key) => key.startsWith("quant:daily-pool:"))).toBe(true);
  });
});
