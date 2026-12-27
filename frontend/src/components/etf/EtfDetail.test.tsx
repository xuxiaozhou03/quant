import { afterEach, describe, expect, it, vi } from "vitest";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import EtfDetail from "./EtfDetail";
import { staticDataClient } from "../../lib/data-client";

const manifest = {
  latest_feature_date: "2026-12-25",
  universe: { etf_count: 1 },
  etfs: [{
    code: "510300.SH",
    name: "测试沪深300ETF",
    category_id: "broad",
    category_name: "沪深300",
    category_parent_name: "宽基指数",
    scale: 1000000000,
    index_name: "沪深300",
    index_code: "000300.SH",
    feature_date: "2026-12-25",
    feature_path: "features/etf/510300.SH.json",
    kline_path: "klines/510300.SH.json",
    valuation_paths: { PE: "valuation/000300.SH/PE.json", PB: null, PS: null },
    latest: { feature_date: "2026-12-25", return_20d: 0.08, return_60d: 0.12, volatility_20d: 0.16, return_20d_rank: 10, return_60d_rank: 12, amount_ma_20d: 2000000000, pe_percentile: 90 },
  }],
};
const feature = {
  code: "510300.SH",
  index_code: "000300.SH",
  fields: ["date", "return_20d", "volatility_20d", "pe_percentile"],
  data: [["2026-12-23", 0.04, 0.12, 80], ["2026-12-24", 0.06, 0.14, 85], ["2026-12-25", 0.08, 0.16, 90]],
};
const kline = {
  code: "510300.SH",
  adjustment: "前复权",
  fields: ["date", "open", "high", "low", "close", "volume", "amount"],
  data: [["2026-12-23", 3.8, 3.9, 3.7, 3.85, 1000, 1000000], ["2026-12-24", 3.85, 3.95, 3.8, 3.9, 1100, 1200000], ["2026-12-25", 3.9, 4, 3.88, 3.98, 1200, 1400000]],
};
const pe = {
  fields: ["date", "value", "historical_percentile"],
  data: [["2026-12-24", 12.8, 88], ["2026-12-25", 13.1, 90]],
};

afterEach(() => {
  staticDataClient.clear();
  vi.unstubAllGlobals();
});

describe("ETF detail", () => {
  it("loads history, feature snapshots, charts and available index valuations", async () => {
    const fetcher = vi.fn(async (input: RequestInfo | URL) => {
      const url = String(input);
      const payload = url.endsWith("/manifest.json") ? manifest
        : url.endsWith("/features/etf/510300.SH.json") ? feature
        : url.endsWith("/klines/510300.SH.json") ? kline
        : pe;
      return new Response(JSON.stringify(payload), { status: 200, headers: { "Content-Type": "application/json" } });
    });
    vi.stubGlobal("fetch", fetcher);
    render(<EtfDetail code="510300.SH" />);
    expect(await screen.findByRole("heading", { name: "测试沪深300ETF" })).toBeInTheDocument();
    expect(screen.getAllByText("20 日收益").length).toBeGreaterThan(0);
    expect(screen.getAllByText("8.00%").length).toBeGreaterThan(0);
    expect(screen.getByRole("img", { name: "前复权收盘价历史走势" })).toBeInTheDocument();
    expect(screen.getByRole("img", { name: "20 日收益率历史走势" })).toBeInTheDocument();
    expect(screen.getByText("PE 估值")).toBeInTheDocument();
    expect(screen.getAllByText("历史分位 90.00%").length).toBeGreaterThan(0);
    await waitFor(() => expect(fetcher).toHaveBeenCalledTimes(4));
    fireEvent.change(screen.getByLabelText("历史区间"), { target: { value: "60" } });
    expect(screen.getByText("显示 3 / 3 个交易日")).toBeInTheDocument();
  });

  it("shows a clear missing-ETF error", async () => {
    vi.stubGlobal("fetch", vi.fn(async () => new Response(JSON.stringify({
      latest_feature_date: "2026-12-25", universe: { etf_count: 0 }, etfs: [],
    }), { status: 200, headers: { "Content-Type": "application/json" } })));
    render(<EtfDetail code="999999.SH" />);
    expect(await screen.findByRole("alert")).toHaveTextContent("找不到 ETF：999999.SH");
    expect(screen.getByRole("link", { name: "返回 ETF 列表" })).toHaveAttribute("href", "#/etfs");
  });
});
