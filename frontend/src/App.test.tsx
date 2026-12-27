import { render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import App from "./App";
import { staticDataClient } from "./lib/data-client";

const manifest = {
  latest_feature_date: "2026-12-25",
  universe: { etf_count: 2 },
  datasets: { market_daily: "analysis/market/daily.json", market_leaders_index: "market/daily_leaders/index.json" },
};
const fields = ["date", "return_1d_count", "return_1d_advancers", "return_1d_decliners", "return_1d_unchanged", "return_1d_advancing_ratio", "return_1d_declining_ratio", "return_1d_unchanged_ratio", "return_1d_mean", "return_1d_median", "return_1d_p90", "return_1d_p10", "return_1d_max", "return_1d_min", "market_state"];
const daily = { fields, data: [["2026-12-25", 2, 1, 1, 0, 0.5, 0.5, 0, 0.01, 0.005, 0.02, -0.01, 0.04, -0.02, "strong_normal_risk"]] };
const leadersIndex = { schema_version: 1, years: { "2026": "market/daily_leaders/2026.json" } };
const leaders = {
  schema_version: 1,
  dates: [{
    date: "2026-12-25", sample_count: 2,
    top: [{ code: "510300.SH", name: "沪深300ETF", category_id: "broad", category_name: "沪深300", category_parent_name: "宽基指数", return_1d: 0.04, return_20d: 0.08 }],
    bottom: [{ code: "159915.SZ", name: "创业板ETF", category_id: "broad", category_name: "创业板", category_parent_name: "宽基指数", return_1d: -0.02, return_20d: -0.05 }],
    categories: [{ category_id: "broad", category_parent_name: "宽基指数", category_name: "沪深300", count: 2, advancers: 1, decliners: 1, mean_return_1d: 0.01, median_return_1d: 0.01 }],
  }],
};

afterEach(() => {
  staticDataClient.clear();
  vi.unstubAllGlobals();
  window.location.hash = "";
});

describe("market overview", () => {
  it("loads static datasets and renders the selected market snapshot", async () => {
    const fetcher = vi.fn(async (input: RequestInfo | URL) => {
      const url = String(input);
      const payload = url.endsWith("/manifest.json") ? manifest
        : url.endsWith("/analysis/market/daily.json") ? daily
        : url.endsWith("/market/daily_leaders/index.json") ? leadersIndex : leaders;
      return new Response(JSON.stringify(payload), { status: 200, headers: { "Content-Type": "application/json" } });
    });
    vi.stubGlobal("fetch", fetcher);
    window.location.hash = "#/market";
    render(<App />);
    expect(await screen.findByText("上涨 ETF")).toBeInTheDocument();
    expect(await screen.findByText("沪深300ETF")).toBeInTheDocument();
    expect(screen.getByText("创业板ETF")).toBeInTheDocument();
    expect(screen.getByText(/宽基指数/)).toBeInTheDocument();
    expect(screen.getByLabelText("交易日期")).toHaveValue("2026-12-25");
    await waitFor(() => expect(fetcher).toHaveBeenCalledTimes(4));
  });

  it("shows a clear error when static data cannot be loaded", async () => {
    vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new Error("offline")));
    window.location.hash = "#/market";
    render(<App />);
    expect(await screen.findByRole("alert")).toHaveTextContent("静态数据请求失败");
    expect(screen.getByText("市场数据暂时无法加载")).toBeInTheDocument();
  });
  it("renders the ETF page for the legacy #/etfs route", async () => {
    const etfManifest = {
      latest_feature_date: "2026-12-25",
      universe: { etf_count: 1 },
      etfs: [{ code: "510300.SH", name: "测试ETF", category_id: "broad", category_name: "沪深300", category_parent_name: "宽基指数", scale: 100 }],
      datasets: { etf_latest: "analysis/etf/latest.json" },
    };
    const etfLatest = {
      schema_version: 1, dataset: "etf_latest", feature_date: "2026-12-25",
      universe: { etf_count: 1, membership_mode: "current_filtered_universe_not_point_in_time" },
      fields: ["code", "return_1d", "return_5d", "return_20d", "return_60d", "return_120d", "return_250d"],
      data: [["510300.SH", 0.01, 0.02, 0.03, 0.04, null, null]],
    };
    vi.stubGlobal("fetch", vi.fn(async (input: RequestInfo | URL) => new Response(
      JSON.stringify(String(input).endsWith("/manifest.json") ? etfManifest : etfLatest),
      { status: 200, headers: { "Content-Type": "application/json" } },
    )));
    window.location.hash = "#/etfs";
    render(<App />);
    expect(await screen.findByText("测试ETF")).toBeInTheDocument();
    expect(screen.getByText("特征日期 2026-12-25 · 全市场样本排名")).toBeInTheDocument();
  });

});
